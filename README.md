# A Decision Support System for Retail Credit Risk Management

Course project — Data Warehouses and Decision Support Systems (CO4031).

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

## Data setup

1. Download the Berka dataset from the team Google Drive: <https://drive.google.com/drive/folders/1kw1WWZBwQXvj_pmTDb5OAvPwbm0S4mZD?usp=sharing>
2. Put the folder Berka_Dataset into `data/raw/`:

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

