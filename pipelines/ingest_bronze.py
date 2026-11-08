"""
Bronze layer: load the raw Berka CSV files into Parquet, unchanged.

    data/raw/Berka_Dataset/*.csv  ->  data/bronze/*.parquet

Rules of the Bronze layer:
  - Keep the data exactly as received: every column is read as text, nothing is cleaned or converted.
  - Add metadata columns so every row can be traced back to its source:
      _source_system   which bank system the table represents
      _source_file     the CSV file it came from
      _load_timestamp  when this load ran (UTC)
  - Re-running the script overwrites the Parquet files (full reload).

Run from the repository root:
    python3 -m pip install -r requirements.txt
    python3 -m pipelines.ingest_bronze
"""

from datetime import datetime, timezone
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw" / "Berka_Dataset"
BRONZE_DIR = ROOT / "data" / "bronze"

# Table name -> source system it represents (report, Section 3.3)
SOURCES = {
    "account": "core_banking",
    "client": "core_banking",
    "disp": "core_banking",
    "trans": "core_banking",
    "order": "core_banking",
    "card": "card_management",
    "loan": "loan_management",
    "district": "regional_statistics",
}


def count_csv_rows(path: Path) -> int:
    """Number of data rows in a CSV file (lines minus header, ignoring a trailing empty line)."""
    with open(path, "rb") as f:
        lines = [line for line in f if line.strip()]
    return len(lines) - 1


def ingest_table(con: duckdb.DuckDBPyConnection, table: str, source_system: str, load_ts: str) -> tuple[int, int]:
    src = RAW_DIR / f"{table}.csv"
    dst = BRONZE_DIR / f"{table}.parquet"

    con.execute(
        f"""
        COPY (
            SELECT
                *,
                '{source_system}'      AS _source_system,
                '{src.name}'           AS _source_file,
                TIMESTAMP '{load_ts}'  AS _load_timestamp
            FROM read_csv(
                '{src.as_posix()}',
                delim = ';',
                header = true,
                quote = '"',
                all_varchar = true
            )
        ) TO '{dst.as_posix()}' (FORMAT parquet, COMPRESSION zstd)
        """
    )

    parquet_rows = con.execute(f"SELECT count(*) FROM read_parquet('{dst.as_posix()}')").fetchone()[0]
    return count_csv_rows(src), parquet_rows


def main() -> None:
    missing = [f"{t}.csv" for t in SOURCES if not (RAW_DIR / f"{t}.csv").exists()]
    if missing:
        raise SystemExit(f"Missing files in {RAW_DIR}: {', '.join(missing)}")

    BRONZE_DIR.mkdir(parents=True, exist_ok=True)
    load_ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    con = duckdb.connect()

    print(f"Bronze load started at {load_ts} UTC")
    print(f"{'table':<10} {'source system':<20} {'csv rows':>10} {'parquet rows':>13}  check")
    all_ok = True
    for table, system in SOURCES.items():
        csv_rows, parquet_rows = ingest_table(con, table, system, load_ts)
        ok = csv_rows == parquet_rows
        all_ok &= ok
        print(f"{table:<10} {system:<20} {csv_rows:>10,} {parquet_rows:>13,}  {'OK' if ok else 'MISMATCH'}")

    print("Bronze load finished: all tables OK" if all_ok else "Bronze load finished WITH ERRORS")
    if not all_ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()