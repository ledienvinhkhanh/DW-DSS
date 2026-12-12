"""Decision store: approval routing, four-eyes rule, append-only reviews."""
import json
from datetime import date

import pytest

from app.decisions import USERS, can_review, load, record, review, route

CO, BM, CR1, CR2 = USERS["CO-01"], USERS["BM-01"], USERS["CR-01"], USERS["CR-02"]


def test_routing_rules():
    assert route("approve", "approve", 100_000, CO)[0] == "approved"
    assert route("reject", "approve", 100_000, CO)[0] == "rejected"
    assert route("approve", "reject", 100_000, CO)[2] == 3          # override of Reject -> Credit Risk
    assert route("approve", "approve", 300_000, CO)[2] == 2         # above CO limit -> branch manager
    assert route("approve", "approve", 500_000, CO)[2] == 3         # above BM limit too -> Credit Risk
    assert route("approve", "approve", 300_000, BM)[0] == "approved"
    assert route("refer", "refer", 100_000, CO)[2] == 2
    assert route("refer", "refer", 100_000, CR1)[2] == 3            # top level refers to a peer


def _record(db, maker, decision, recommendation, amount=100_000, comment="checked salary slip"):
    return record(maker=maker, account_id=1, application_date=date(1998, 12, 31), amount=amount, term_months=36,
                  model_name="m", model_version="v", policy_threshold=0.16, pd_value=0.3, grade="E",
                  recommendation=recommendation, recommendation_reason="", top_reasons_json=json.dumps([]),
                  features_json="{}", officer_decision=decision, comment=comment, db_path=db)


def test_override_needs_comment(tmp_path):
    with pytest.raises(ValueError):
        _record(tmp_path / "d.duckdb", CO, "approve", "reject", comment=" ")


def test_four_eyes_and_append_only(tmp_path):
    db = tmp_path / "d.duckdb"
    row = _record(db, CR1, "approve", "reject")
    pending = load(db).iloc[0]
    assert pending["status"] == "pending"
    assert can_review(pending, CR1)[0] is False                     # own decision
    assert can_review(pending, BM)[0] is False                      # level too low
    with pytest.raises(PermissionError):
        review(row["decision_id"], BM, "approve", "", db_path=db)
    review(row["decision_id"], CR2, "approve", "ok", db_path=db)
    done = load(db).iloc[0]
    assert done["status"] == "approved" and done["reviewer_id"] == "CR-02"
    assert done["initial_status"] == "pending"                      # original row untouched
    with pytest.raises(PermissionError):
        review(row["decision_id"], CR2, "reject", "", db_path=db)   # closed
