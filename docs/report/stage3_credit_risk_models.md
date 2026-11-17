# Stage 3 — EDA and credit risk models

Data: Gold star schema (`data/gold/warehouse.duckdb`). 682 loans, 76 defaults (status B or D, 11.1%); 448 running loans (C or D), 45 in arrears (D).
All numbers below come from `ml/models/metrics_*.json` and the EDA notebook; rerun the scripts to refresh them.

## 1. EDA (`notebooks/01_eda.ipynb`, figures `fig/eda_*.png`)
- Strongest signal is account stress before the loan: share of negative-balance transactions (12m) has Spearman rho 0.56 with default; minimum balance (6m) -0.35.
- Defaulters have a thinner cushion (balance/loan 0.14 vs 0.34), higher payment/income (0.21 vs 0.15) and lower income.
- Largest-amount quintile defaults at 21.9% vs 4.4% for the smallest. Duration, age, gender, district salary/unemployment show little spread.
- **Right-censoring:** 1998 loans default at 2.5% vs 13-20% earlier, so `loan_year` is not used as a feature.

## 2. Features (`ml/features.py`, one row per loan, only data with `trans_date < loan_date`)
| Group | Features |
| --- | --- |
| Loan | `amount`, `duration_months`, `monthly_payment`, `total_cost_ratio` (payments x duration / amount) |
| Client / account | `client_age`, `is_female`, `statement_frequency`, `account_age_days`, `has_card_account` (card issued before loan), `has_history_{3,6,12}m` |
| District | `avg_salary`, `unemployment_rate_1996`, `urban_ratio_pct`, `entrepreneurs_per_1000`, `inhabitants`, `crimes_per_1000` |
| Behaviour, windows 3/6/12 months before loan | `n_txn`, `income` (credits excl. interest), `expense` (debits), `avg/min/max/std_balance`, `neg_balance_share`, `cash_wd_share`, `n_partners` |
| Affordability / trend | `last_balance`, `avg_monthly_income_6m`, `avg_monthly_expense_6m`, `payment_to_income`, `balance_to_loan`, `savings_rate_6m`, `balance_slope_6m` (per 30 days), `income_prev6m`, `income_change_6m` |

Not used for training: `loan_year` (censoring) and `n_standing_orders` (orders are undated; 1 order => 0% default looked like leakage; dropping it cost about 0.015 ROC-AUC).
Leakage test: `tests/test_features.py` recomputes `last_balance` and 6m income independently from Silver.

## 3. Credit scoring model (`ml/train_scoring.py`)
Stratified 80/20 holdout; model selection by 3x5 repeated CV on the training part; calibrated (sigmoid). Selected: XGBoost, depth 2, 200 trees.

| Evaluation | ROC-AUC | PR-AUC | KS |
| --- | --- | --- | --- |
| Amount-only logistic baseline (CV) | 0.59 | 0.21 | 0.24 |
| Logistic regression, all features (CV) | 0.88 | 0.64 | 0.68 |
| XGBoost depth 2, 200 trees (CV) | 0.91 | 0.70 | 0.74 |
| Holdout (15 defaults) | 0.93 | 0.72 | 0.76 |
| Time split: train <= 1996, test 1997-98 | 0.94 | 0.60 | 0.76 |

Risk bands (quintiles of out-of-fold PD): A 0.7%, B 1.5%, C 2.9%, D 4.4%, E 46% observed default rate. The model isolates the riskiest fifth well but barely separates A-D.
Top SHAP drivers: `min_balance_6m/12m/3m`, `n_partners_3m`, `last_balance`, `balance_to_loan`. Figures: `fig/model_01_*.png`, `fig/model_02_*.png`.

## 4. Early-warning model (`ml/early_warning.py`)
Running loans, label = status D, behaviour in the 1/3/6 months up to 1998-12-31, plus loan context and the out-of-fold origination PD. Loan-repayment debits are excluded (a missed payment is the arrears event). XGBoost depth 3; CV ROC-AUC 0.96 (std 0.03), PR-AUC 0.82.

| Light | Loans | In arrears |
| --- | --- | --- |
| red (top 10%) | 45 | 33 (73%) |
| amber (next 15%) | 67 | 8 (12%) |
| green | 336 | 4 (1.2%) |

Ablation (ROC-AUC): all 0.96; without origination PD 0.86; origination PD only 0.91; behaviour only 0.82; loan terms only 0.73.

## 5. Approval threshold (`ml/threshold.py`, `fig/model_03_threshold.png`)
Approve if PD < threshold. Per-loan economics (assumptions): repaid = +margin x amount x years; default = -LGD x amount; reject = 0. Defaults LGD 0.6, margin 8%.

| Policy | Threshold | Approval | Default rate (approved) | Profit |
| --- | --- | --- | --- | --- |
| Approve all | - | 100% | 11.1% | 16.45M |
| Profit-max | 0.22 | 86.7% | 3.7% | 21.77M |
| Default rate <= 8% | 0.75 | 96.3% | 7.9% | 19.73M |

Sensitivity over LGD 0.4-0.8 and margin 4-12% is in `ml/models/threshold.json`; the model beats approve-all in every scenario.

## 6. Using the models (`ml/score.py`)
- `score_loan(features_df)` -> per loan: `pd`, `band`, `decision`, `top_reasons` (SHAP).
- `early_warning_table()` -> watch-list: `loan_id`, `ew_score`, `light`, `top_reason`.
- `ml.threshold.optimise(loans, lgd, margin)` -> for the Policy What-if Simulator.

## 7. Limitations
- Small data: 682 loans, 76 defaults (15 in the holdout, 45 early-warning positives); CV std of PR-AUC is about 0.09-0.12. Treat metrics as approximate.
- One bank, 1990s Czech data; no reject inference (outcomes exist only for approved loans).
- Cost assumptions (LGD, margin) are placeholders; profit is realised on historical loans, not forecast.
- Early warning detects current arrears from a single end-of-data snapshot; it does not forecast future arrears from a time series.
- The early-warning ranking leans on the origination PD (ablation above).
- Bands and PDs are bimodal: most loans sit below 0.1 PD, so thresholds between roughly 0.2 and 0.7 give similar decisions.
