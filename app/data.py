"""Data access for the app. Reads the Gold warehouse (read-only) and the Stage 3 model outputs.

Nothing here retrains or rewrites anything: PDs are the out-of-fold scores from ml/train_scoring.py,
risk grades use the band edges stored in pd_model.joblib, the default policy threshold comes from
ml/models/threshold.json.
"""
import json

import joblib
import numpy as np
import pandas as pd
import streamlit as st

from ml.db import ROOT, connect

MODELS = ROOT / "ml" / "models"
GRADES = list("ABCDE")  # A = lowest risk
AGE_GROUPS = ["Under 30", "30–44", "45+"]

LOANS_SQL = """
select
    l.loan_id,
    a.account_id,
    strptime(cast(l.loan_date_key as varchar), '%Y%m%d')::date as loan_date,
    l.amount::double          as amount,
    l.duration_months,
    l.monthly_payment::double as monthly_payment,
    l.default_label,
    s.status,
    s.status_description,
    s.is_running,
    d.district_id,
    d.district_name,
    d.region,
    c.gender,
    date_diff('year', c.birth_date,
              strptime(cast(l.loan_date_key as varchar), '%Y%m%d')::date) as client_age
from fact_loan l
join dim_account a     using (account_sk)
join dim_client c      using (client_sk)
join dim_loan_status s using (loan_status_sk)
join dim_district d    on d.district_sk = l.district_sk
"""


def _query(sql: str) -> pd.DataFrame:
    con = connect()
    try:
        return con.execute(sql).df()
    finally:
        con.close()


@st.cache_data(show_spinner=False)
def loans() -> pd.DataFrame:
    """One row per loan (682) with dimensions, outcome, out-of-fold PD and risk grade."""
    df = _query(LOANS_SQL)
    oof = pd.read_parquet(MODELS / "oof_pd.parquet")[["loan_id", "pd"]]
    df = df.merge(oof, on="loan_id", how="left")

    edges = joblib.load(MODELS / "pd_model.joblib")["band_edges"]
    df["grade"] = np.array(GRADES)[np.searchsorted(edges, df["pd"])]

    df["loan_date"] = pd.to_datetime(df["loan_date"])
    df["year"] = df["loan_date"].dt.year
    df["quarter"] = df["loan_date"].dt.to_period("Q").dt.start_time
    df["month"] = df["loan_date"].dt.to_period("M").dt.start_time
    df["age_group"] = pd.cut(df["client_age"], [0, 29, 44, 200], labels=AGE_GROUPS).astype(str)
    df["region"] = df["region"].str.replace(r"^(\w)", lambda m: m.group(1).upper(), regex=True)
    return df.sort_values("loan_id").reset_index(drop=True)


@st.cache_data(show_spinner=False)
def data_as_of() -> pd.Timestamp:
    con = connect()
    try:
        key = con.execute("select max(date_key) from fact_transaction").fetchone()[0]
    finally:
        con.close()
    return pd.to_datetime(str(key), format="%Y%m%d")


@st.cache_data(show_spinner=False)
def default_threshold() -> float:
    return float(json.loads((MODELS / "threshold.json").read_text())["profit_max"]["threshold"])


def policy_threshold() -> float:
    """Active approval threshold: set by the Policy Simulator, else the Stage 3 profit-max value."""
    return float(st.session_state.get("policy_threshold", default_threshold()))

