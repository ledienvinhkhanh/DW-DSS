# A Decision Support System for Retail Credit Risk Management

Course project — Data Warehouses and Decision Support Systems (CO4031).

A decision support system for retail credit risk built on a data lakehouse (Bronze → Silver → Gold), with analytics, a credit scoring model and an interactive application for decision makers.

## Repository structure

```
DW-DSS/
├── data/                 # not committed to Git
│   ├── raw/
│   │   └── Berka_Dataset/  # the 8 Berka CSV files (download from Google Drive)
│   ├── bronze/           # raw data as loaded (Parquet)
│   ├── silver/           # cleaned data
│   └── gold/             # data warehouse (star schema)
├── pipelines/            # data ingestion (raw -> bronze)
├── dbt/
│   ├── models/
│   │   ├── silver/       # cleaning models
│   │   └── gold/         # dimension and fact models
│   └── tests/            # data quality tests
├── orchestration/
│   └── dags/             # Airflow DAGs
├── ml/                   # features, training, scoring
│   └── models/           # trained models (not committed)
├── app/                  # Streamlit decision support application
│   └── pages/            # one page per module
├── notebooks/            # EDA and experiments
├── docs/
│   ├── report/           # final report
│   └── diagrams/         # architecture, star schema
└── tests/                # code tests
```

## Project progress

| Stage | Content | Status |
| :---- | :---- | :---- |
| 1 | Data preparation (Bronze, Silver) | ✅ Done |
| 2 | Data warehouse (Gold star schema) | ✅ Done |
| 3 | EDA and credit risk models | ✅ Done |
| 4 | Decision support application | ⏳ To do |

---

## Stage 1 — Data preparation ✅

### What was done

**1\. Data collection and check**

- Source: Berka financial dataset (PKDD'99), 8 tables representing the bank's source systems.  
- Checked all files: row counts, unique primary keys, no duplicate rows, and all 8 foreign-key relationships valid. \| Table \| Rows \| Source system \| \| \--- \| \--- \| \--- \| \| account \| 4,500 \| Core banking \| \| client \| 5,369 \| Core banking \| \| disp \| 5,369 \| Core banking \| \| trans \| 1,056,320 \| Core banking \| \| order \| 6,471 \| Core banking \| \| card \| 892 \| Card management \| \| loan \| 682 \| Loan management \| \| district \| 77 \| Regional statistics \|

**2\. Bronze layer** — `pipelines/ingest_bronze.py`

- Loads the 8 raw CSV files into Parquet (`data/bronze/`) without changing any value.  
- Adds lineage columns: `_source_system`, `_source_file`, `_load_timestamp`.  
- Checks that the row count of every Parquet file matches its CSV file. **3\. Silver layer** — dbt models in `dbt/models/silver/`

8 cleaning models, written as Parquet files to `data/silver/`:

| Model | Main cleaning |
| :---- | :---- |
| `slv_account` | Dates `YYMMDD` → DATE; statement frequency translated |
| `slv_client` | `birth_number` decoded into birth date and gender (month \+ 50 \= female) |
| `slv_disp` | Client–account role (owner / disponent) |
| `slv_card` | Issue date suffix  `00:00:00` removed |
| `slv_loan` | Status A–D described; labels `is_default` (B, D) and `is_running` (C, D) |
| `slv_order` | Payment purpose translated; blank values → `unknown` |
| `slv_trans` | `VYBER` mapped to debit; empty operation → `interest_credit`; Czech codes translated; `signed_amount` added |
| `slv_district` | Columns A1–A16 renamed; missing 1995 values of Jesenik filled from 1996 and flagged |

38 dbt data tests (unique, not\_null, accepted\_values, relationships) — all passing.

### Key figures

- 682 loans, of which 76 are defaults (status B or D) → **default rate 11.1%**.  
- 448 running loans (status C or D), of which 45 are in arrears.  
- Transactions from 1993-01-01 to 1998-12-31.

---

## Stage 2 — Data warehouse ⏳

- Build the Gold layer star schema in DuckDB with dbt.  
- 6 dimensions: date, client, account, district, transaction type, loan status.  
- 3 facts: transactions, monthly account snapshot, loans.  
- Data tests for the Gold layer; OLAP queries for KPIs.

## Stage 3 — EDA and credit risk models ✅

Full write-up: [`docs/report/stage3_credit_risk_models.md`](http://docs/report/stage3_credit_risk_models.md).

- `notebooks/01_eda.ipynb` — EDA of loans, clients, accounts, districts; figures in `docs/report/fig/`.  
- `ml/features.py` — 61 loan features built only from data before the loan date (leakage test in `tests/`).  
- `ml/train_scoring.py` — probability-of-default model (calibrated XGBoost, SHAP, risk bands A–E): holdout ROC-AUC 0.93, time-split 0.94.  
- `ml/early_warning.py` — early-warning model and red/amber/green watch-list for the 448 running loans.  
- `ml/threshold.py` — approval threshold optimisation (default LGD 0.6, margin 8%: threshold 0.22, profit \+32% vs approving all).  
- `ml/score.py` — API for Stage 4: `score_loan()`, `early_warning_table()`.

## 

## Stage 4 — Decision support application ⏳

- Streamlit application with modules: Executive Dashboard, Loan Decision Assistant, Policy What-if Simulator, Early Warning Monitor, Data Pipeline Monitor.  
- OLAP dashboards; pipeline orchestration; evaluation and demo.

---

## How to run

### Requirements

- Python 3.9 or later (3.11+ recommended)  
- Install the packages, from the repository root:

```sh
python3 -m pip install -r requirements.txt
```

### Data setup

1. Download the Berka dataset from the team Google Drive: [https\://drive.google.com/drive/folders/1kw1WWZBwQXvj\_pmTDb5OAvPwbm0S4mZD?usp=sharing](https://drive.google.com/drive/folders/1kw1WWZBwQXvj_pmTDb5OAvPwbm0S4mZD?usp=sharing)  
2. Put the folder Berka\_Dataset into `data/raw/`:

```
data/raw/Berka_Dataset/
├── account.csv
├── card.csv
├── client.csv
├── disp.csv
├── district.csv
├── loan.csv
├── order.csv
└── trans.csv
```

The data is not committed to Git.

### Run Stage 1

```sh
# 1. Bronze: raw CSV -> data/bronze/*.parquet   (run from the repository root)
python3 -m pipelines.ingest_bronze
 
# 2. Silver: build the 8 models and run the 38 tests   (run from the dbt/ folder)
cd dbt
python3 -m dbt.cli.main build --profiles-dir .
cd ..
```

### Run Stage 3

Close DBeaver (or any tool holding `data/gold/warehouse.duckdb`) first. From the repository root:

```sh
python3 -m ml.features        # -> ml/features/loan_features.parquet
python3 -m ml.train_scoring   # PD model, oof_pd.parquet, figures
python3 -m ml.early_warning   # early-warning model and watch-list
python3 -m ml.threshold       # approval threshold
python3 -m pytest tests       # leakage and API tests
```

Run order matters: `early_warning` and `threshold` read the output of `train_scoring`.

### Expected results (Stage 1\)

- Bronze: `Bronze load finished: all tables OK`  
- Silver: `Done. PASS=46 WARN=0 ERROR=0`

**Run Stage 4 (Streamlit Application)**

Make sure Stages 1–3 have been run first so that `data/gold/warehouse.duckdb`, `ml/models/`, and `ml/features/` exist locally.

**Option 1 — Docker (Recommended)**

From the repository root:

```
docker compose up -d --build
 
```

Open **http\://localhost:8501** in your browser. To stop the container:

```
docker compose down
 
```

**Option 2 — Local Python**

From the repository root:

```
python3 -m pip install streamlit plotly
 streamlit run app/Home.py
 
```

Open **http\://localhost:8501** in your browser.

---

