import os
import pandas as pd
import streamlit as st

from ml.db import connect
from ml.features import OUT as FEATURES_PATH
from ml.score import early_warning_table
from ml.threshold import load_loans


def get_olap_dashboard_url() -> str:
    """Lấy link nhúng OLAP dashboard từ biến môi trường hoặc .streamlit/secrets.toml."""
    env_url = os.getenv("SUPERSET_DASHBOARD_URL", "").strip()
    if env_url:
        return env_url
    try:
        return str(st.secrets.get("SUPERSET_DASHBOARD_URL", "")).strip()
    except Exception:
        return ""


@st.cache_data(ttl=600)
def query_gold(sql: str) -> pd.DataFrame:
    con = connect()
    try:
        return con.sql(sql).df()
    finally:
        con.close()


@st.cache_data
def get_loan_features() -> pd.DataFrame:
    return pd.read_parquet(FEATURES_PATH)


@st.cache_data
def get_threshold_loans() -> pd.DataFrame:
    return load_loans()


@st.cache_data
def get_early_warning() -> pd.DataFrame:
    return early_warning_table()