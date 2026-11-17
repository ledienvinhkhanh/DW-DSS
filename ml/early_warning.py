"""Early-warning model for running loans (status C/D). Label: D = in arrears.
Run: python -m ml.early_warning   -> ml/models/ew_model.joblib, ew_watchlist.parquet, metrics_ew.json

shortcut: a single snapshot at the end of the data (1998-12-31), not a monthly time series of snapshots;
upgrade to rolling monthly snapshots if more positives are needed.
"""
import json

import joblib
import numpy as np
import pandas as pd
import shap
from sklearn.calibration import CalibratedClassifierCV
from sklearn.model_selection import RepeatedStratifiedKFold, StratifiedKFold, cross_val_predict

from ml.db import ROOT, connect
from ml.modeling import SEED, logistic, metrics, xgb

MODELS = ROOT / "ml" / "models"
ASOF = "1998-12-31"  # last transaction date in the data
LABEL = "in_arrears"
WIN = (1, 3, 6)


def build_ew_features() -> pd.DataFrame:
    """One row per running loan, behaviour measured in the 1/3/6 months up to ASOF.
    Loan-repayment debits (purpose = loan_payment) are excluded from expenses: a missed repayment is the
    arrears event itself, so using it would just restate the label."""
    w = ",".join(f"""
        count(*) filter (where d > snap_date - interval {m} month) as n_txn_{m}m,
        coalesce(sum(amount) filter (where d > snap_date - interval {m} month and direction = 'credit'
                                     and operation <> 'interest_credit'), 0) as income_{m}m,
        coalesce(sum(amount) filter (where d > snap_date - interval {m} month and direction = 'debit'
                                     and purpose <> 'loan_payment'), 0) as expense_{m}m,
        min(balance_after) filter (where d > snap_date - interval {m} month) as min_balance_{m}m,
        avg(balance_after) filter (where d > snap_date - interval {m} month) as avg_balance_{m}m,
        avg((balance_after < 0)::int) filter (where d > snap_date - interval {m} month) as neg_balance_share_{m}m"""
                 for m in WIN)
    sql = f"""
    with L as (
        select l.loan_id, l.account_sk, l.amount, l.duration_months, l.monthly_payment, s.status,
               strptime(cast(l.loan_date_key as varchar), '%Y%m%d')::date as loan_date, date '{ASOF}' as snap_date
        from fact_loan l join dim_loan_status s using (loan_status_sk)
        where s.is_running
    ),
    T as (
        select L.loan_id, L.snap_date, t.trans_id, t.amount, t.balance_after, tt.direction, tt.operation, tt.purpose,
               strptime(cast(t.date_key as varchar), '%Y%m%d')::date as d
        from L join fact_transaction t using (account_sk)
        join dim_transaction_type tt using (transaction_type_sk)
    ),
    g as (
        select loan_id, {w},
            arg_max(balance_after, (d, trans_id)) as last_balance,
            coalesce(sum(amount) filter (where d <= snap_date - interval 3 month and d > snap_date - interval 6 month
                and direction = 'credit' and operation <> 'interest_credit'), 0) as income_prev3m,
            regr_slope(balance_after, epoch(d)) filter (where d > snap_date - interval 6 month) * 86400 * 30 as balance_slope_6m
        from T where d <= snap_date group by loan_id
    )
    select L.loan_id, (L.status = 'D')::int as {LABEL},
        L.amount, L.duration_months, L.monthly_payment,
        date_diff('month', L.loan_date, L.snap_date) as months_since_start,
        greatest(L.duration_months - date_diff('month', L.loan_date, L.snap_date), 0) as remaining_months,
        g.* exclude (loan_id),
        (g.income_3m / 3) / L.monthly_payment as inflow_to_payment_3m,
        (g.income_1m) / L.monthly_payment as inflow_to_payment_1m,
        g.income_3m / 3 / nullif(g.income_prev3m / 3, 0) as income_change_3m,
        g.last_balance / L.monthly_payment as balance_in_payments
    from L left join g using (loan_id) order by L.loan_id
    """
    con = connect()
    try:
        return con.sql(sql).df()
    finally:
        con.close()


def main():
    MODELS.mkdir(parents=True, exist_ok=True)
    df = build_ew_features()
    oof_pd = pd.read_parquet(MODELS / "oof_pd.parquet").set_index("loan_id")["pd"]
    df["pd_at_origination"] = df.loan_id.map(oof_pd)  # out-of-fold PD from Task 3.3
    y = df[LABEL]
    X = df.drop(columns=["loan_id", LABEL]).astype(float)
    print(f"{len(df)} running loans, {int(y.sum())} in arrears ({y.mean():.3f})")

    cands = {"logistic": lambda: logistic(0.1), "xgb_d2": lambda: xgb(2, 100, 5.0), "xgb_d3": lambda: xgb(3, 100, 5.0)}
    table = {}
    for name, make in cands.items():
        rows = [metrics(y.iloc[te], make().fit(X.iloc[tr], y.iloc[tr]).predict_proba(X.iloc[te])[:, 1])
                for tr, te in RepeatedStratifiedKFold(n_splits=5, n_repeats=3, random_state=SEED).split(X, y)]
        r = pd.DataFrame(rows)
        table[name] = {**r.mean().round(4).to_dict(), "roc_auc_std": round(r.roc_auc.std(), 4), "pr_auc_std": round(r.pr_auc.std(), 4)}
    print(pd.DataFrame(table).T.to_string())
    best = max(table, key=lambda k: table[k]["pr_auc"])
    print("selected:", best)

    # out-of-fold scores = honest scores for the watch-list; lights by rank (red = top 10%, amber = next 15%)
    mk = lambda: CalibratedClassifierCV(cands[best](), method="sigmoid", cv=5)
    oof = cross_val_predict(mk(), X, y, cv=StratifiedKFold(5, shuffle=True, random_state=SEED), method="predict_proba")[:, 1]
    red, amber = np.quantile(oof, [0.90, 0.75])
    light = np.where(oof >= red, "red", np.where(oof >= amber, "amber", "green"))
    cap = (pd.DataFrame({"light": light, "y": y}).groupby("light")["y"].agg(n="size", in_arrears="sum", rate="mean").round(3))
    print(cap)

    final = mk().fit(X, y)
    raw = cands[best]().fit(X, y)
    if hasattr(raw, "get_booster"):
        sv = shap.TreeExplainer(raw).shap_values(X)
    else:
        imp, sc, lr = (s for _, s in raw.steps)
        Z = sc.transform(imp.transform(X))
        sv = shap.LinearExplainer(lr, Z).shap_values(Z)
    j = np.argmax(np.abs(sv), axis=1)
    reason = [f"{X.columns[k]} ({'raises' if sv[i, k] > 0 else 'lowers'} risk)" for i, k in enumerate(j)]
    watch = pd.DataFrame({"loan_id": df.loan_id, "ew_score": oof, "light": light, "top_reason": reason,
                          "in_arrears": y, "monthly_payment": df.monthly_payment, "last_balance": df.last_balance}
                         ).sort_values("ew_score", ascending=False)
    watch.to_parquet(MODELS / "ew_watchlist.parquet", index=False)
    joblib.dump(dict(model=final, raw=raw, columns=list(X.columns), name=best, red=float(red), amber=float(amber)),
                MODELS / "ew_model.joblib")
    (MODELS / "metrics_ew.json").write_text(json.dumps(
        dict(cv=table, selected=best, lights=cap.reset_index().to_dict("records")), indent=2))
    print(watch.head(8).to_string(index=False))


if __name__ == "__main__":
    main()
