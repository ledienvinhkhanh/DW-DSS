"""Shared helpers for the PD model and the early-warning model."""
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score, roc_curve
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

SEED = 42


def ks(y, p):
    fpr, tpr, _ = roc_curve(y, p)
    return float(np.max(tpr - fpr))


def recall_at_reject(y, p, frac=0.2):
    """Share of defaults caught when the riskiest `frac` of applicants are rejected."""
    y = np.asarray(y)
    top = np.argsort(-np.asarray(p))[: int(round(len(y) * frac))]
    return float(y[top].sum() / y.sum())


def metrics(y, p):
    return dict(roc_auc=roc_auc_score(y, p), pr_auc=average_precision_score(y, p), ks=ks(y, p),
                brier=brier_score_loss(y, p), recall_at_20pct_reject=recall_at_reject(y, p))


def logistic(C=0.1):
    return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(),
                         LogisticRegression(C=C, class_weight="balanced", max_iter=2000))


def xgb(max_depth=2, n_estimators=150, spw=1.0):
    return XGBClassifier(max_depth=max_depth, n_estimators=n_estimators, learning_rate=0.05, subsample=0.8,
                         colsample_bytree=0.8, min_child_weight=3, reg_lambda=5, scale_pos_weight=spw,
                         eval_metric="logloss", random_state=SEED, n_jobs=1)


def design_matrix(df, columns=None):
    """Numeric design matrix; one-hot for statement_frequency. Pass `columns` to align at scoring time."""
    X = pd.get_dummies(df, columns=["statement_frequency"], dtype=float).astype(float)
    return X.reindex(columns=columns, fill_value=0.0) if columns is not None else X
