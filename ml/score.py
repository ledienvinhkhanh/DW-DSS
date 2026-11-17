"""Scoring API for the app. score_loan(features_df) -> one dict per row: pd, band, top_reasons."""
from functools import lru_cache

import json

import joblib
import numpy as np
import pandas as pd
import shap

from ml.db import ROOT
from ml.modeling import design_matrix

MODEL_PATH = ROOT / "ml" / "models" / "pd_model.joblib"
BANDS = list("ABCDE")  # A = lowest risk


@lru_cache(maxsize=1)
def load_model():
    art = joblib.load(MODEL_PATH)
    art["explainer"] = shap.TreeExplainer(art["raw"])  # shortcut: tree models only; logistic would need LinearExplainer
    art["threshold"] = json.loads((ROOT / "ml" / "models" / "threshold.json").read_text())["profit_max"]["threshold"]
    return art


def score_loan(features: pd.DataFrame, top_k: int = 3, threshold: float | None = None) -> list[dict]:
    """`features` has the columns of ml/features.py output (extra id/label columns are ignored)."""
    art = load_model()
    thr = art["threshold"] if threshold is None else threshold
    X = design_matrix(features, art["columns"])
    p = art["model"].predict_proba(X)[:, 1]
    sv = art["explainer"].shap_values(X)
    out = []
    for i in range(len(X)):
        order = np.argsort(-np.abs(sv[i]))[:top_k]
        reasons = [{"feature": X.columns[j], "value": float(X.iloc[i, j]), "shap": float(sv[i, j]),
                    "direction": "raises risk" if sv[i, j] > 0 else "lowers risk"} for j in order]
        out.append({"pd": float(p[i]), "band": BANDS[int(np.searchsorted(art["band_edges"], p[i]))], "decision": "approve" if p[i] < thr else "reject", "top_reasons": reasons})
    return out


def early_warning_table() -> pd.DataFrame:
    """Watch-list of running loans, riskiest first: loan_id, ew_score, light (red/amber/green), top_reason."""
    return pd.read_parquet(ROOT / "ml" / "models" / "ew_watchlist.parquet")
