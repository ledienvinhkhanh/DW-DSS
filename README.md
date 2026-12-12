# A Decision Support System for Retail Credit Risk Management

Course project, Data Warehouses and Decision Support Systems (CO4031), Group 01.

A credit decision support system for a retail bank. Raw data from the bank's source systems is loaded into a
lakehouse (Bronze → Silver → Gold star schema in DuckDB), analysed with a credit scoring model, and delivered
through an interactive Streamlit application with one screen per decision maker.

| Module | Decision maker | Business question |
| --- | --- | --- |
| Executive Dashboard | Head of Retail Banking | What is the default rate and exposure by district, period, term and client segment? |
| Loan Decision Assistant | Credit officers, branch managers | What is this applicant's probability of default, and why? |
| Policy What-if Simulator | Head of Credit Risk Management | Which approval cut-off balances volume, losses and profit? |
| Early Warning Monitor | Head of Credit Risk Management | Which running loans show signs of deterioration? |

---

## Architecture

```
data/raw/*.csv  ──(Python)──▶  Bronze (Parquet)  ──(dbt)──▶  Silver (Parquet)  ──(dbt)──▶  Gold (DuckDB star schema)
                                                                                                │
                                                     ml/  features → PD model → early warning → threshold
                                                                                                │
                                                                         app/  Streamlit (4 modules)
```

| Layer | Tool | Location |
| --- | --- | --- |
| Bronze: raw files as received + lineage columns | Python + DuckDB | `pipelines/ingest_bronze.py` → `data/bronze/` |
| Silver: cleaned, typed, translated | dbt (8 models) | `dbt/models/silver/` → `data/silver/` |
| Gold: 3 facts + 6 dimensions | dbt (9 models) | `dbt/models/gold/` → `data/gold/warehouse.duckdb` |
| Models: PD, early warning, threshold | pandas, scikit-learn, XGBoost, SHAP | `ml/` → `ml/models/` |
| Application | Streamlit + Plotly | `app/` |
| Decision log (credit decisions, reviews) | DuckDB | `data/app/decisions.duckdb` (created on first use) |

**Gold layer:** `fact_transaction` (one row per transaction), `fact_account_monthly` (one row per account per month),
`fact_loan` (one row per loan); dimensions `dim_date`, `dim_client` (SCD Type 2 structure), `dim_account`,
`dim_district`, `dim_transaction_type`, `dim_loan_status`.

## Repository structure

```
DW-DSS/
├── data/                    # generated, not committed to Git
│   ├── raw/Berka_Dataset/   # the 8 Berka CSV files (download, see below)
│   ├── bronze/  silver/  gold/
│   └── app/                 # decision log of the application
├── pipelines/               # raw CSV -> Bronze
├── dbt/                     # Silver and Gold models + data tests
├── ml/                      # features, PD model, early warning, threshold, scoring API
├── app/
│   ├── main.py              # entry point
│   ├── views/               # one file per module
│   └── assets/              # logo, district map (GeoJSON)
├── notebooks/01_eda.ipynb   # exploratory data analysis
├── docs/report/             # report material and figures
└── tests/                   # pytest tests
```

---

## How to run

The whole pipeline runs on a laptop in about 2 to 3 minutes. Every command below is run from the
**repository root** unless it says otherwise.

### 1. Requirements

| | macOS | Windows |
| --- | --- | --- |
| Python | 3.12 (`brew install python@3.12` or python.org) | 3.12 from [python.org](https://www.python.org/downloads/), tick **"Add python.exe to PATH"** |
| Extra | `brew install libomp` (OpenMP runtime needed by XGBoost) | nothing extra |
| Shell | Terminal (zsh) | PowerShell |

Python 3.9 and older are not supported (the code uses `X | None` type hints). Python 3.12 is the tested version.

### 2. Get the code and create a virtual environment

**macOS**

```bash
git clone <repository-url> DW-DSS
cd DW-DSS
python3.12 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

**Windows (PowerShell)**

```powershell
git clone <repository-url> DW-DSS
cd DW-DSS
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell refuses to run `Activate.ps1` ("running scripts is disabled on this system"), run this once and
activate again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

In Command Prompt (cmd) use `.venv\Scripts\activate.bat` instead.

When the environment is active the prompt starts with `(.venv)`. All commands below assume it is active, so
`python` means the environment's Python 3.12. Activate it again in every new terminal.

### 3. Add the data

1. Download the `Berka_Dataset` folder from the team Google Drive:
   <https://drive.google.com/drive/folders/1kw1WWZBwQXvj_pmTDb5OAvPwbm0S4mZD?usp=sharing>
2. Put the 8 CSV files in `data/raw/Berka_Dataset/`:

```
data/raw/Berka_Dataset/
├── account.csv   card.csv    client.csv   disp.csv
└── district.csv  loan.csv    order.csv    trans.csv
```

### 4. Build the data warehouse

The commands are the same on macOS and Windows.

```bash
# 4.1 Bronze: raw CSV -> data/bronze/*.parquet
python -m pipelines.ingest_bronze

# 4.2 Silver + Gold: 17 dbt models and 82 data tests (run inside the dbt folder)
cd dbt
python -m dbt.cli.main build --profiles-dir .
cd ..
```

Expected output:

- Bronze: `Bronze load finished: all tables OK`
- dbt: `Done. PASS=99 WARN=0 ERROR=0 SKIP=0` (17 models + 82 tests)

### 5. Train the models

Run in this order: each step reads the output of the previous one.

```bash
python -m ml.features        # loan features            -> ml/features/loan_features.parquet
python -m ml.train_scoring   # PD model, grades, SHAP   -> ml/models/pd_model.joblib, oof_pd.parquet
python -m ml.early_warning   # early-warning model      -> ml/models/ew_model.joblib, ew_watchlist.parquet
python -m ml.threshold       # approval cut-off         -> ml/models/threshold.json
```

Expected results: PD model ROC-AUC about 0.93 on holdout, 682 loans with an 11.1% default rate,
448 running loans of which 45 are in arrears.

### 6. Run the tests (optional)

```bash
python -m pytest tests
```

Expected: `10 passed`. The tests check leakage-free features, scoring, threshold logic and the decision log.

### 7. Start the application

```bash
streamlit run app/main.py
```

The app opens at <http://localhost:8501>. Stop it with `Ctrl + C` in the terminal.

### Quick reference: full run

**macOS**

```bash
source .venv/bin/activate
python -m pipelines.ingest_bronze
cd dbt && python -m dbt.cli.main build --profiles-dir . && cd ..
python -m ml.features && python -m ml.train_scoring && python -m ml.early_warning && python -m ml.threshold
streamlit run app/main.py
```

**Windows (PowerShell)**

```powershell
.venv\Scripts\Activate.ps1
python -m pipelines.ingest_bronze
cd dbt; python -m dbt.cli.main build --profiles-dir .; cd ..
python -m ml.features; python -m ml.train_scoring; python -m ml.early_warning; python -m ml.threshold
streamlit run app/main.py
```

---

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `Cannot open ... warehouse.duckdb` / `IO Error: Could not set lock on file` | Another program holds the database. Close DBeaver (or any SQL client) and stop the Streamlit app before running `dbt build` or the `ml` scripts. This happens most often on Windows. |
| `Missing files in data/raw/Berka_Dataset` | The CSV files are missing or in a sub-folder. Put the 8 files directly in `data/raw/Berka_Dataset/`. |
| macOS: `XGBoostError: ... libxgboost.dylib could not be loaded` | Run `brew install libomp`. |
| `TypeError: unsupported operand type(s) for \|` | Wrong Python version. Check `python --version` shows 3.12 and that `.venv` is active. |
| `ModuleNotFoundError: No module named 'ml'` or `'pipelines'` | Run the command from the repository root, not from a sub-folder. |
| `FileNotFoundError: ... oof_pd.parquet` or `pd_model.joblib` | Step 5 was skipped or run out of order. Run the four `ml` commands again in order. |
| Windows: `py` is not recognised | Use `python -m venv .venv` and check that `python --version` shows 3.12. |
| The app shows old numbers after a rebuild | In the app menu (top right) choose **Clear cache**, or restart `streamlit run`. |

## Notes

- **Data:** Berka financial dataset (PKDD'99 Discovery Challenge), real anonymised data from a Czech retail bank,
  1993 to 1998. It represents the bank's four source systems: core banking, card management, loan management and
  regional statistics. A loan is a default when its status is B (finished, not paid) or D (running, in arrears).
- **Assumptions:** interest margin (8% a year) and loss given default (60%) are assumed values; change them in the
  Policy What-if Simulator. Lending limits of the simulated users in the decision log are also assumptions.
- **Early warning:** scores are computed on one snapshot at 31 Dec 1998; the data has no month-by-month history of
  arrears.
- **District map:** a simplified copy of `okresy.json` from
  [siwekm/czech-geojson](https://github.com/siwekm/czech-geojson) (CC-BY-4.0), stored in `app/assets/`.
- Model write-up: [`docs/report/stage3_credit_risk_models.md`](docs/report/stage3_credit_risk_models.md).
