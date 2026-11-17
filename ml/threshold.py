"""Approval threshold optimisation. Run: python -m ml.threshold  -> ml/models/threshold.json, threshold_sweep.csv

Policy: approve a loan if its PD < threshold. Economics per loan (all assumptions, change them in the app):
  approved & repaid   : + margin * amount * duration/12     (interest margin over the loan life)
  approved & defaulted: - lgd * amount                      (loss given default)
  rejected            :   0
Profit is measured on the historical loans using out-of-fold PDs (ml/train_scoring.py), i.e. on
decisions the model would have made without having seen that loan.
"""
import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ml.db import ROOT
from ml.features import OUT, TARGET

MODELS = ROOT / "ml" / "models"
FIG = ROOT / "docs" / "report" / "fig"
LGD, MARGIN, MAX_DEFAULT_RATE = 0.6, 0.08, 0.08  # defaults: assumptions, not facts from the data
GRID = np.round(np.arange(0.01, 1.0, 0.01), 2)


def load_loans() -> pd.DataFrame:
    oof = pd.read_parquet(MODELS / "oof_pd.parquet")[["loan_id", "pd"]]
    f = pd.read_parquet(OUT, columns=["loan_id", TARGET, "amount", "duration_months"])
    return f.merge(oof, on="loan_id")


def sweep(loans: pd.DataFrame, lgd=LGD, margin=MARGIN, grid=GRID) -> pd.DataFrame:
    gain = np.where(loans[TARGET] == 1, -lgd * loans.amount, margin * loans.amount * loans.duration_months / 12)
    rows = []
    for t in grid:
        a = (loans["pd"] < t).to_numpy()
        n = a.sum()
        rows.append(dict(threshold=t, approval_rate=n / len(loans), n_approved=int(n),
                         default_rate=loans[TARGET][a].mean() if n else np.nan, profit=float(gain[a].sum())))
    return pd.DataFrame(rows)


def optimise(loans: pd.DataFrame, lgd=LGD, margin=MARGIN, max_default_rate=MAX_DEFAULT_RATE) -> dict:
    s = sweep(loans, lgd, margin)
    best = s.loc[s.profit.idxmax()]
    ok = s[s.default_rate <= max_default_rate]
    cons = ok.loc[ok.approval_rate.idxmax()] if len(ok) else None  # None: no threshold meets the cap
    return dict(lgd=lgd, margin=margin, max_default_rate=max_default_rate,
                profit_max=best.to_dict(), constrained=None if cons is None else cons.to_dict(),
                approve_all_profit=float(s.profit.iloc[-1]), sweep=s)


def main():
    MODELS.mkdir(parents=True, exist_ok=True)
    loans = load_loans()
    r = optimise(loans)
    s = r.pop("sweep")
    s.to_csv(MODELS / "threshold_sweep.csv", index=False)

    sens = []
    for lgd in (0.4, 0.6, 0.8):
        for m in (0.04, 0.08, 0.12):
            o = optimise(loans, lgd, m)
            sens.append(dict(lgd=lgd, margin=m, **{k: o["profit_max"][k] for k in ("threshold", "approval_rate", "default_rate", "profit")},
                             approve_all_profit=o["approve_all_profit"]))
    sens = pd.DataFrame(sens)
    r["sensitivity"] = sens.to_dict("records")
    (MODELS / "threshold.json").write_text(json.dumps(r, indent=2, default=float))
    print("defaults: LGD", LGD, "margin", MARGIN, "| approve-all profit", round(r["approve_all_profit"]))
    print("profit-max:", {k: round(v, 3) for k, v in r["profit_max"].items()})
    print("constrained (default rate <= 8%):", None if r["constrained"] is None else {k: round(v, 3) for k, v in r["constrained"].items()})
    print(sens.round(3).to_string(index=False))

    FIG.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    ax[0].plot(s.threshold, s.profit / 1e6); ax[0].axvline(r["profit_max"]["threshold"], color="red", ls="--")
    ax[0].set(title="Profit vs PD threshold", xlabel="approve if PD < threshold", ylabel="profit (millions)")
    ax[1].plot(s.approval_rate, s.default_rate * 100); ax[1].axhline(MAX_DEFAULT_RATE * 100, color="red", ls="--")
    ax[1].set(title="Approval rate vs default rate of approved", xlabel="approval rate", ylabel="default rate (%)")
    plt.tight_layout(); plt.savefig(FIG / "model_03_threshold.png", dpi=150)


if __name__ == "__main__":
    main()
