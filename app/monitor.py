"""Early-warning data for the app, built from the Stage 3 outputs (nothing in ml/ is changed).

* Scores and red/amber/green lights: ml/models/ew_watchlist.parquet (out-of-fold, as of 31 Dec 1998).
* Reasons: SHAP of the early-warning model (`raw` in ew_model.joblib) on the same features that
  ml.early_warning.build_ew_features() produced for training, plus the out-of-fold origination PD.
* The data is one snapshot at the end of 1998: there is no month-by-month history of scores.
"""
import re

import joblib
import numpy as np
import pandas as pd
import shap
import streamlit as st

from app.data import MODELS, _query, loans
from ml.early_warning import LABEL, build_ew_features
from ml.score import early_warning_table

_W = {"1m": "last month", "3m": "last 3 months", "6m": "last 6 months"}
EW_TEXT = {
    "amount": ("Loan amount", "czk"), "duration_months": ("Loan term", "months"),
    "monthly_payment": ("Monthly instalment", "czk"), "months_since_start": ("Loan age", "months"),
    "remaining_months": ("Months left to pay", "months"), "last_balance": ("Balance at month end", "czk"),
    "income_prev3m": ("Income 4 to 6 months ago", "czk"), "balance_slope_6m": ("Balance trend per month", "czk"),
    "inflow_to_payment_3m": ("Income / instalment", "ratio"), "inflow_to_payment_1m": ("Income / instalment, last month", "ratio"),
    "income_change_3m": ("Income change vs 3 months before", "ratio"),
    "balance_in_payments": ("Balance in instalments", "ratio"), "pd_at_origination": ("PD at origination", "pct"),
}
for w, txt in _W.items():
    EW_TEXT |= {f"n_txn_{w}": ("Transactions", "num"), f"income_{w}": ("Income", "czk"),
                f"expense_{w}": ("Spending (excluding loan repayments)", "czk"),
                f"min_balance_{w}": ("Lowest balance", "czk"), f"avg_balance_{w}": ("Average balance", "czk"),
                f"neg_balance_share_{w}": ("Time below zero", "pct")}


def _fmt(unit: str, v) -> str:
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "no data"
    return {"czk": f"CZK {v:,.0f}", "pct": f"{v:.0%}", "ratio": f"{v:.2f}×", "months": f"{v:.0f} months",
            "num": f"{v:,.0f}"}[unit]


@st.cache_resource(show_spinner=False)
def _model():
    art = joblib.load(MODELS / "ew_model.joblib")
    art["explainer"] = shap.TreeExplainer(art["raw"])
    return art


@st.cache_data(show_spinner=False)
def ew_features() -> pd.DataFrame:
    """Same frame as ml.early_warning.main() builds before training (one row per running loan)."""
    df = build_ew_features()
    oof = pd.read_parquet(MODELS / "oof_pd.parquet").set_index("loan_id")["pd"]
    df["pd_at_origination"] = df["loan_id"].map(oof)
    return df


@st.cache_data(show_spinner=False)
def watchlist() -> pd.DataFrame:
    """One row per running loan: light, score, exposure, origination grade, district, main reason."""
    w = early_warning_table()
    f = ew_features()
    info = loans().set_index("loan_id")[["district_name", "region", "grade", "amount", "duration_months", "loan_date",
                                         "account_id"]]
    out = (w.merge(f[["loan_id", "remaining_months", "months_since_start"]], on="loan_id")
           .join(info, on="loan_id"))
    out["remaining_exposure"] = out["monthly_payment"] * out["remaining_months"]  # scheduled, no interest in Berka
    reasons = factor_shap()
    top = reasons.loc[reasons.groupby("loan_id")["shap"].idxmax()].set_index("loan_id")
    out["main_reason"] = out["loan_id"].map(top["label"])
    out["status"] = np.where(out["in_arrears"] == 1, "In arrears", "On time")
    return out.sort_values("ew_score", ascending=False).reset_index(drop=True)


@st.cache_data(show_spinner=False)
def factor_shap() -> pd.DataFrame:
    """Long table (loan_id, label, value_text, shap); 1/3/6-month versions of a measure are summed (SHAP adds up)."""
    art = _model()
    f = ew_features()
    X = f.drop(columns=["loan_id", LABEL]).astype(float)[art["columns"]]
    sv = art["explainer"].shap_values(X)
    rows = []
    for i, lid in enumerate(f["loan_id"]):
        fam = {}
        for j, col in enumerate(art["columns"]):
            key = re.sub(r"_(?:1|3|6)m$", "", col)
            label, unit = EW_TEXT.get(col, (col, "num"))
            d = fam.setdefault(key, dict(loan_id=lid, label=label, shap=0.0, value_text=_fmt(unit, X.iat[i, j]),
                                         rep=None))
            d["shap"] += float(sv[i, j])
            if col.endswith("_3m") or d["rep"] is None:  # show the 3-month value for windowed measures
                d["value_text"] = _fmt(unit, X.iat[i, j]) + (" (3 m)" if re.search(r"_(?:1|3|6)m$", col) else "")
                d["rep"] = col
        rows += fam.values()
    return pd.DataFrame(rows).drop(columns="rep")


def balance_history(account_id: int, end: str = "1998-12-31", months: int = 12) -> pd.DataFrame:
    end_ts = pd.Timestamp(end)
    return _query(f"""
        select strptime(cast(m.month_key as varchar), '%Y%m%d')::date as month,
               m.min_balance::double as min_balance, m.closing_balance::double as closing_balance
        from fact_account_monthly m join dim_account a using (account_sk)
        where a.account_id = {int(account_id)}
          and m.month_key >= {int(f"{(end_ts - pd.DateOffset(months=months - 1)):%Y%m}01")}
          and m.month_key <= {int(f"{end_ts:%Y%m%d}")}
        order by 1""")


def lights() -> tuple[float, float]:
    art = _model()
    return float(art["red"]), float(art["amber"])
