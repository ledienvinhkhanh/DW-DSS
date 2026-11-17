"""Credit scoring (probability of default). Run: python -m ml.train_scoring"""
import json

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shap
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.metrics import PrecisionRecallDisplay, RocCurveDisplay, confusion_matrix
from sklearn.model_selection import RepeatedStratifiedKFold, StratifiedKFold, cross_val_predict, train_test_split

from ml.db import ROOT
from ml.features import ID_COLS, OUT, TARGET
from ml.modeling import SEED, design_matrix, logistic, metrics, xgb

MODELS = ROOT / "ml" / "models"
FIG = ROOT / "docs" / "report" / "fig"
# loan_year is excluded: 1998 loans are right-censored (EDA insight 7); it is used only for the time split.
# n_standing_orders is dropped too: orders are undated (snapshot) and 1 order => 0% default looks like leakage.
DROP = ID_COLS + [TARGET, "loan_year", "n_standing_orders"]
AMOUNT_ONLY = ["amount", "duration_months", "monthly_payment"]
CANDIDATES = {
    "logistic": lambda: logistic(0.1),
    **{f"xgb_d{d}_n{n}": (lambda d=d, n=n: xgb(d, n, 3.0)) for d in (2, 3) for n in (100, 200)},
}


def cv_scores(make, X, y):
    """Mean/std of metrics over 3x repeated stratified 5-fold."""
    rows = []
    for tr, te in RepeatedStratifiedKFold(n_splits=5, n_repeats=3, random_state=SEED).split(X, y):
        m = make().fit(X.iloc[tr], y.iloc[tr])
        rows.append(metrics(y.iloc[te], m.predict_proba(X.iloc[te])[:, 1]))
    r = pd.DataFrame(rows)
    return r.mean().to_dict(), r.std().to_dict()


def main():
    MODELS.mkdir(parents=True, exist_ok=True)
    df = pd.read_parquet(OUT)
    y = df[TARGET]
    X = design_matrix(df.drop(columns=DROP))

    Xtr, Xho, ytr, yho = train_test_split(X, y, test_size=0.2, stratify=y, random_state=SEED)

    # 1. model selection by repeated CV on the training part only
    table = {}
    for name, make in {"amount_only_logit": None, **CANDIDATES}.items():
        m, s = cv_scores(lambda: logistic(1.0), Xtr[AMOUNT_ONLY], ytr) if make is None else cv_scores(make, Xtr, ytr)
        table[name] = {**{k: round(v, 4) for k, v in m.items()},
                       "roc_auc_std": round(s["roc_auc"], 4), "pr_auc_std": round(s["pr_auc"], 4)}
    res = pd.DataFrame(table).T
    print(res[["roc_auc", "roc_auc_std", "pr_auc", "pr_auc_std", "ks", "brier", "recall_at_20pct_reject"]].to_string())
    best = res.drop(index="amount_only_logit")["pr_auc"].idxmax()
    print("selected:", best)
    make = CANDIDATES[best]

    # 2. calibrated model, one-shot holdout evaluation
    cal = CalibratedClassifierCV(make(), method="sigmoid", cv=5).fit(Xtr, ytr)
    p_ho = cal.predict_proba(Xho)[:, 1]
    ho = metrics(yho, p_ho)
    thr = np.sort(p_ho)[::-1][int(round(len(p_ho) * 0.2)) - 1]
    cm = confusion_matrix(yho, p_ho >= thr).tolist()
    print("holdout:", {k: round(v, 4) for k, v in ho.items()}, "confusion@top20%:", cm)

    # 3. time-based robustness: train on loans up to 1996, test on 1997-1998
    early = (df.loan_year <= 1996).values
    tm = CalibratedClassifierCV(make(), method="sigmoid", cv=5).fit(X[early], y[early])
    time_m = metrics(y[~early], tm.predict_proba(X[~early])[:, 1])
    print("time split (<=1996 -> 1997+):", {k: round(v, 4) for k, v in time_m.items()})

    # 4. out-of-fold PDs on all data (bands, reliability plot and the threshold task)
    oof = cross_val_predict(CalibratedClassifierCV(make(), method="sigmoid", cv=5), X, y,
                            cv=StratifiedKFold(5, shuffle=True, random_state=SEED), method="predict_proba")[:, 1]
    pd.DataFrame({"loan_id": df.loan_id, "pd": oof, "default_label": y}).to_parquet(MODELS / "oof_pd.parquet", index=False)
    edges = np.quantile(oof, [0.2, 0.4, 0.6, 0.8]).tolist()  # bands A (lowest PD) .. E
    band = np.array(list("ABCDE"))[np.searchsorted(edges, oof)]
    bands = (pd.DataFrame({"band": band, "pd": oof, "y": y}).groupby("band")
             .agg(n=("y", "size"), mean_pd=("pd", "mean"), default_rate=("y", "mean")).round(3))
    print(bands)

    # 5. final fit on all data; `raw` (uncalibrated, same family) is what SHAP explains
    final = CalibratedClassifierCV(make(), method="sigmoid", cv=5).fit(X, y)
    raw = make().fit(X, y)
    joblib.dump(dict(model=final, raw=raw, columns=list(X.columns), band_edges=edges, name=best), MODELS / "pd_model.joblib")
    (MODELS / "metrics_scoring.json").write_text(json.dumps(
        dict(cv=table, holdout=ho, time_split=time_m, selected=best, holdout_confusion_top20=cm,
             bands=bands.reset_index().to_dict("records")), indent=2))

    # 6. figures
    FIG.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(1, 3, figsize=(15, 4.2))
    RocCurveDisplay.from_predictions(yho, p_ho, ax=ax[0]); ax[0].set_title("Holdout ROC")
    PrecisionRecallDisplay.from_predictions(yho, p_ho, ax=ax[1]); ax[1].set_title("Holdout precision-recall")
    fr, mp = calibration_curve(y, oof, n_bins=6, strategy="quantile")
    ax[2].plot(mp, fr, "o-"); ax[2].plot([0, 1], [0, 1], "k--")
    ax[2].set(title="Reliability (out-of-fold)", xlabel="predicted PD", ylabel="observed rate")
    plt.tight_layout(); plt.savefig(FIG / "model_01_roc_pr_calibration.png", dpi=150); plt.close()

    if hasattr(raw, "get_booster"):
        sv = shap.TreeExplainer(raw).shap_values(X)
    else:
        imp, sc, lr = (s for _, s in raw.steps)
        Z = sc.transform(imp.transform(X))
        sv = shap.LinearExplainer(lr, Z).shap_values(Z)
    shap.summary_plot(sv, X, max_display=15, show=False)
    plt.savefig(FIG / "model_02_shap_summary.png", dpi=150, bbox_inches="tight"); plt.close()
    top = pd.Series(np.abs(sv).mean(0), index=X.columns).sort_values(ascending=False).head(10)
    print("top SHAP features:\n", top.round(3).to_string())


if __name__ == "__main__":
    main()
