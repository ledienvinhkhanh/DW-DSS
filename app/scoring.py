"""Scoring helpers for the Loan Decision Assistant.

New applications are scored with exactly the Stage 3 pipeline:
  * features come from ml.features.build_loan_features(), run against a one-row `fact_loan`
    (the application) placed next to the read-only Gold tables, so the SQL is the same one the
    model was trained on (checked: rebuilding historical loans this way reproduces
    ml/features/loan_features.parquet exactly);
  * PD, grade and SHAP reasons come from ml.score.score_loan().
Nothing in ml/ is modified.
"""
import threading
import time
from unittest import mock

import duckdb
import numpy as np
import pandas as pd
import streamlit as st

import ml.features as F
from ml.db import GOLD_DB, SILVER
from ml.score import load_model, score_loan

from app.data import GRADES, MODELS, _query

_LOCK = threading.Lock()  # build_loan_features() reads the module-level `connect`; patch it one call at a time
GOLD_TABLES = ["dim_account", "dim_client", "dim_district", "fact_transaction", "dim_transaction_type"]
TERMS = [12, 24, 36, 48, 60]

# ---- plain-language names for model features (officers read these, not column names) ---------------
_W = {"3m": "last 3 months", "6m": "last 6 months", "12m": "last 12 months"}
FEATURE_TEXT: dict[str, tuple[str, str]] = {
    "amount": ("Loan amount", "czk"), "duration_months": ("Loan term", "months"),
    "monthly_payment": ("Monthly instalment", "czk"), "total_cost_ratio": ("Total repaid / amount", "ratio"),
    "client_age": ("Client age", "years"), "is_female": ("Client is female", "bool"),
    "account_age_days": ("Account age", "days"), "avg_salary": ("District average salary", "czk"),
    "unemployment_rate_1996": ("District unemployment", "pct_raw"), "urban_ratio_pct": ("District urban share", "pct_raw"),
    "entrepreneurs_per_1000": ("District entrepreneurs per 1,000", "num"), "inhabitants": ("District population", "num"),
    "crimes_per_1000": ("District crimes per 1,000", "num1"), "has_card_account": ("Card issued before application", "bool"),
    "last_balance": ("Balance on application day", "czk"), "income_prev6m": ("Income 7–12 months ago", "czk"),
    "balance_slope_6m": ("Balance trend, last 6 months (per month)", "czk"),
    "avg_monthly_income_6m": ("Average monthly income", "czk"), "avg_monthly_expense_6m": ("Average monthly spending", "czk"),
    "payment_to_income": ("Instalment / monthly income", "pct"), "balance_to_loan": ("Balance / loan amount", "pct"),
    "savings_rate_6m": ("Share of income saved, last 6 months", "pct"), "income_change_6m": ("Income change vs previous 6 months", "ratio"),
    "statement_frequency_monthly": ("Monthly statements", "bool"), "statement_frequency_weekly": ("Weekly statements", "bool"),
    "statement_frequency_after_transaction": ("Statement after each transaction", "bool"),
}
for w, txt in _W.items():
    FEATURE_TEXT |= {
        f"n_txn_{w}": (f"Transactions, {txt}", "num"), f"income_{w}": (f"Income, {txt}", "czk"),
        f"expense_{w}": (f"Spending, {txt}", "czk"), f"avg_balance_{w}": (f"Average balance, {txt}", "czk"),
        f"min_balance_{w}": (f"Lowest balance, {txt}", "czk"), f"max_balance_{w}": (f"Highest balance, {txt}", "czk"),
        f"std_balance_{w}": (f"Balance volatility, {txt}", "czk"),
        f"neg_balance_share_{w}": (f"Transactions with negative balance, {txt}", "pct"),
        f"cash_wd_share_{w}": (f"Cash withdrawals share, {txt}", "pct"),
        f"n_partners_{w}": (f"Distinct payment partners, {txt}", "num"),
        f"has_history_{w}": (f"Account history ≥ {txt.split()[1]} months", "bool"),
    }


def fmt_value(feature: str, v) -> str:
    unit = FEATURE_TEXT.get(feature, (feature, "num"))[1]
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "no data"
    return {"czk": lambda: f"CZK {v:,.0f}", "pct": lambda: f"{v:.0%}", "pct_raw": lambda: f"{v:.1f}%",
            "ratio": lambda: f"{v:.2f}×", "years": lambda: f"{v:.0f} years", "days": lambda: f"{v:,.0f} days",
            "months": lambda: f"{v:.0f} months", "bool": lambda: "yes" if v >= 0.5 else "no",
            "num1": lambda: f"{v:.1f}", "num": lambda: f"{v:,.0f}"}[unit]()


def feature_label(feature: str) -> str:
    return FEATURE_TEXT.get(feature, (feature.replace("_", " "), ""))[0]


# ---- reference data ----------------------------------------------------------------------------------
@st.cache_data(show_spinner=False)
def accounts() -> pd.DataFrame:
    """Every account with its owner: the population an officer can open an application for."""
    df = _query(f"""
        select a.account_id, a.open_date, d.district_name, c.gender, c.birth_date,
               l.loan_id as past_loan_id
        from dim_account a
        join dim_district d on d.district_sk = a.district_sk
        join read_parquet('{(SILVER / 'slv_disp.parquet').as_posix()}') di
             on di.account_id = a.account_id and di.disp_type = 'owner'
        join dim_client c on c.client_id = di.client_id
        left join fact_loan l on l.account_sk = a.account_sk
        order by a.account_id""")
    df["open_date"] = pd.to_datetime(df["open_date"])
    df["birth_date"] = pd.to_datetime(df["birth_date"])
    return df


@st.cache_data(show_spinner=False)
def historical_features() -> pd.DataFrame:
    """Stage 3 features of the 682 historical loans + out-of-fold PD (used for 'similar past loans')."""
    f = pd.read_parquet(F.OUT)
    oof = pd.read_parquet(MODELS / "oof_pd.parquet")[["loan_id", "pd"]]
    return f.merge(oof, on="loan_id")


# ---- features + score for one application --------------------------------------------------------------
def _application_connection(account_id: int, app_date, amount: float, term: int):
    con = duckdb.connect()
    con.execute(f"ATTACH '{GOLD_DB.as_posix()}' AS gold (READ_ONLY)")
    for t in GOLD_TABLES:
        con.execute(f"create view {t} as select * from gold.{t}")
    con.execute(f"""
        create temp table fact_loan as
        select -1 as loan_id, a.account_sk, c.client_sk, a.district_sk,
               cast(strftime(date '{app_date:%Y-%m-%d}', '%Y%m%d') as integer) as loan_date_key,
               {float(amount)}::decimal(12, 2) as amount, {int(term)} as duration_months,
               ({float(amount)} / {int(term)})::decimal(12, 2) as monthly_payment,  -- Berka: instalment = amount / term
               0 as default_label, false as is_running
        from gold.dim_account a
        join read_parquet('{(SILVER / 'slv_disp.parquet').as_posix()}') di
             on di.account_id = a.account_id and di.disp_type = 'owner'
        join gold.dim_client c on c.client_id = di.client_id
        where a.account_id = {int(account_id)}""")
    return con


@st.cache_data(show_spinner=False, max_entries=256)
def application_features(account_id: int, app_date, amount: float, term: int) -> pd.DataFrame:
    with _LOCK, mock.patch.object(F, "connect", lambda: _application_connection(account_id, app_date, amount, term)):
        return F.build_loan_features()


def score(features: pd.DataFrame) -> tuple[dict, pd.DataFrame, float]:
    """-> (result of ml.score.score_loan with every SHAP contribution, contributions table, seconds)."""
    t0 = time.perf_counter()
    res = score_loan(features, top_k=len(load_model()["columns"]))[0]
    secs = time.perf_counter() - t0
    contrib = pd.DataFrame(res["top_reasons"])
    contrib["label"] = contrib["feature"].map(feature_label)
    contrib["value_text"] = [fmt_value(f, v) for f, v in zip(contrib["feature"], contrib["value"])]
    return res, contrib, secs


def band_edges() -> list[float]:
    return list(load_model()["band_edges"])


def grade_of(pd_value: float) -> str:
    return GRADES[int(np.searchsorted(band_edges(), pd_value))]


# ---- recommendation rule -------------------------------------------------------------------------------
def recommend(pd_value: float, threshold: float, history_6m: bool) -> tuple[str, str]:
    """Three-way recommendation built on the active policy threshold.
    reject : PD >= threshold (the policy cut-off set in the Policy Simulator)
    refer  : grade E but under the cut-off, or under 6 months of account history (thin file)
    approve: everything else (grades A–D with enough history)"""
    e_edge = band_edges()[-1]
    if pd_value >= threshold:
        return "reject", f"PD is at or above the policy cut-off of {threshold:.0%}."
    if pd_value >= e_edge:
        return "refer", f"Grade E but under the {threshold:.0%} cut-off, so a senior should take a second look."
    if not history_6m:
        return "refer", "The account has less than 6 months of history, so the score rests on little data."
    return "approve", f"Grades A to D and under the {threshold:.0%} cut-off."


# ---- similar past loans --------------------------------------------------------------------------------
SIMILARITY_FEATURES = ["amount", "duration_months", "min_balance_6m", "last_balance", "balance_to_loan",
                       "payment_to_income", "neg_balance_share_12m", "avg_monthly_income_6m", "n_partners_3m"]


def similar_loans(features: pd.DataFrame, k: int = 8, exclude_loan_id: int | None = None) -> pd.DataFrame:
    """k nearest historical loans on standardised key features (rank-transformed to tame skew)."""
    hist = historical_features()
    if exclude_loan_id is not None:
        hist = hist[hist["loan_id"] != exclude_loan_id]
    cols = SIMILARITY_FEATURES
    both = pd.concat([hist[cols], features[cols]], ignore_index=True).astype(float)
    both = both.fillna(both.median())
    z = both.rank(pct=True).to_numpy()
    dist = np.sqrt(((z[:-1] - z[-1]) ** 2).sum(axis=1))
    idx = np.argsort(dist)[:k]
    out = hist.iloc[idx][["loan_id", "amount", "duration_months", "min_balance_6m", "payment_to_income",
                          "default_label", "pd"]].copy()
    out["similarity"] = 1 - dist[idx] / np.sqrt(len(cols))
    return out
