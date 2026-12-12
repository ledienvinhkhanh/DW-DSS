"""Credit decision store: the app's stand-in for a Loan Origination System (LOS) database.

Kept apart from the Gold warehouse (which stays read-only) in data/app/decisions.duckdb.

Append-only by design: this module only ever INSERTs. A decision is never edited; a second-person
review is a new row in `decision_review`, and the current state is derived in the view
`decision_status`. (DuckDB has no triggers, so append-only is enforced by the code path, not the engine.)

Approval routing (maker-checker / four-eyes, delegated lending authority):
  * every override of the model's recommendation needs a comment;
  * approving an application the model recommends rejecting -> pending, needs Credit Risk (level 3);
  * approving above the maker's lending limit                   -> pending, needs someone whose limit covers it;
  * referring an application                                    -> pending, needs someone more senior;
  * rejecting is final (no money at risk; the override comment is kept for monitoring);
  * a reviewer can never review their own decision.
"""
import hashlib
import os
import threading
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = Path(os.environ.get("APP_DECISIONS_DB", ROOT / "data" / "app" / "decisions.duckdb"))
_LOCK = threading.Lock()  # one writer at a time inside the Streamlit process


@dataclass(frozen=True)
class User:
    user_id: str
    name: str
    role: str
    level: int          # 1 credit officer, 2 branch manager, 3 credit risk
    limit: float        # largest loan this user may approve on their own (CZK)


# Simulated users (no authentication in this project). Limits are assumptions, like LGD and margin.
USERS = {u.user_id: u for u in [
    User("CO-01", "Credit officer 01", "Credit officer", 1, 200_000),
    User("CO-02", "Credit officer 02", "Credit officer", 1, 200_000),
    User("BM-01", "Branch manager 01", "Branch manager", 2, 400_000),
    User("CR-01", "Head of Credit Risk", "Credit risk", 3, float("inf")),
    User("CR-02", "Credit risk manager", "Credit risk", 3, float("inf")),
]}
LEVEL_NAME = {1: "a credit officer", 2: "a branch manager", 3: "Credit Risk"}
# The app has no sign-in: decisions from the Loan Decision Assistant are recorded under one generic officer.
# Lending limits are then not applied; overrides of a Decline and referrals still wait for Credit Risk.
OFFICER = User("OFFICER", "Credit officer", "Credit officer", 1, float("inf"))

SCHEMA = """
create table if not exists credit_decision (
    decision_id           varchar primary key,
    recorded_at           timestamp not null,
    officer_id            varchar not null,
    officer_role          varchar not null,
    account_id            integer not null,
    application_date      date not null,
    amount                double not null,
    term_months           integer not null,
    monthly_payment       double not null,
    model_name            varchar not null,
    model_version         varchar not null,   -- sha256 prefix of ml/models/pd_model.joblib
    policy_threshold      double not null,
    pd                    double not null,
    grade                 varchar not null,
    recommendation        varchar not null,   -- approve | refer | reject
    recommendation_reason varchar,
    top_reasons           json,               -- SHAP factors shown to the officer
    features              json,               -- input snapshot at scoring time
    officer_decision      varchar not null,   -- approve | refer | reject
    is_override           boolean not null,
    comment               varchar,
    initial_status        varchar not null,   -- approved | rejected | pending
    pending_reason        varchar,
    required_level        integer             -- reviewer level needed when pending
);
create table if not exists decision_review (
    review_id     varchar primary key,
    decision_id   varchar not null references credit_decision (decision_id),
    reviewed_at   timestamp not null,
    reviewer_id   varchar not null,
    reviewer_role varchar not null,
    action        varchar not null,           -- approve | reject
    comment       varchar
);
create or replace view decision_status as
select d.*,
       case r.action when 'approve' then 'approved' when 'reject' then 'rejected' else d.initial_status end
           as status,
       r.reviewer_id, r.reviewed_at, r.comment as review_comment
from credit_decision d
left join (select * from decision_review qualify row_number() over (partition by decision_id order by reviewed_at desc) = 1) r
       using (decision_id);
"""


def _connect(db_path: Path = DB_PATH):
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db_path))
    con.execute(SCHEMA)
    return con


def model_version(model_path: Path) -> str:
    return hashlib.sha256(model_path.read_bytes()).hexdigest()[:12]


# ---- routing: pure function, unit-tested -------------------------------------------------------------
def route(decision: str, recommendation: str, amount: float, maker: User) -> tuple[str, str | None, int | None]:
    """-> (initial_status, pending_reason, required_reviewer_level)."""
    if decision == "reject":
        return "rejected", None, None
    if decision == "refer":
        lvl = min(maker.level + 1, 3)
        return "pending", f"referred by the officer for a second opinion; needs {LEVEL_NAME[lvl]}", lvl
    # approve
    if recommendation == "reject":
        return "pending", "approval against a Reject recommendation (override); needs Credit Risk", 3
    if amount > maker.limit:
        lvl = next(u.level for u in sorted(USERS.values(), key=lambda u: u.level) if u.limit >= amount and u.level > maker.level)
        return "pending", f"amount above the officer's limit of CZK {maker.limit:,.0f}; needs {LEVEL_NAME[lvl]}", lvl
    return "approved", None, None


def can_review(row: pd.Series | dict, reviewer: User) -> tuple[bool, str]:
    if row["initial_status"] != "pending" or pd.notna(row.get("reviewer_id")):
        return False, "already closed"
    if row["officer_id"] == reviewer.user_id:
        return False, "you made this decision (four-eyes rule)"
    if reviewer.level < row["required_level"]:
        return False, f"needs {LEVEL_NAME[int(row['required_level'])]}"
    if row["amount"] > reviewer.limit:
        return False, f"amount above your limit of CZK {reviewer.limit:,.0f}"
    return True, ""


# ---- writes (insert only) -------------------------------------------------------------------------------
def record(*, maker: User, account_id: int, application_date, amount: float, term_months: int, model_name: str,
           model_version: str, policy_threshold: float, pd_value: float, grade: str, recommendation: str,
           recommendation_reason: str, top_reasons_json: str, features_json: str, officer_decision: str,
           comment: str, db_path: Path = DB_PATH) -> dict:
    is_override = officer_decision != recommendation
    if is_override and not comment.strip():
        raise ValueError("An override needs a comment.")
    status, reason, level = route(officer_decision, recommendation, amount, maker)
    row = dict(decision_id=uuid.uuid4().hex[:12], recorded_at=datetime.now(), officer_id=maker.user_id,
               officer_role=maker.role, account_id=int(account_id), application_date=application_date,
               amount=float(amount), term_months=int(term_months), monthly_payment=float(amount) / int(term_months),
               model_name=model_name, model_version=model_version, policy_threshold=float(policy_threshold),
               pd=float(pd_value), grade=grade, recommendation=recommendation,
               recommendation_reason=recommendation_reason, top_reasons=top_reasons_json, features=features_json,
               officer_decision=officer_decision, is_override=is_override, comment=comment.strip() or None,
               initial_status=status, pending_reason=reason, required_level=level)
    with _LOCK:
        con = _connect(db_path)
        try:
            cols = ", ".join(row)
            con.execute(f"insert into credit_decision ({cols}) values ({', '.join('?' * len(row))})", list(row.values()))
        finally:
            con.close()
    return row


def review(decision_id: str, reviewer: User, action: str, comment: str, db_path: Path = DB_PATH) -> None:
    if action not in ("approve", "reject"):
        raise ValueError(action)
    with _LOCK:
        con = _connect(db_path)
        try:
            cur = con.execute("select * from decision_status where decision_id = ?", [decision_id]).df()
            if cur.empty:
                raise ValueError(f"Unknown decision {decision_id}")
            ok, why = can_review(cur.iloc[0].to_dict(), reviewer)
            if not ok:
                raise PermissionError(why)
            con.execute("insert into decision_review (review_id, decision_id, reviewed_at, reviewer_id, "
                        "reviewer_role, action, comment) values (?, ?, ?, ?, ?, ?, ?)",
                        [uuid.uuid4().hex[:12], decision_id, datetime.now(), reviewer.user_id, reviewer.role,
                         action, comment.strip() or None])
        finally:
            con.close()


# ---- reads ----------------------------------------------------------------------------------------------
def load(db_path: Path = DB_PATH) -> pd.DataFrame:
    """Every decision with its current status, newest first."""
    if not db_path.exists():
        return pd.DataFrame()
    with _LOCK:
        con = _connect(db_path)
        try:
            return con.execute("select * exclude (features) from decision_status order by recorded_at desc").df()
        finally:
            con.close()
