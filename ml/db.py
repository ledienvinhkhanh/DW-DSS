from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
GOLD_DB = ROOT / "data" / "gold" / "warehouse.duckdb"
SILVER = ROOT / "data" / "silver"


def connect():
    """Read-only connection to the Gold warehouse. Close DBeaver first: it locks the file on Windows."""
    try:
        return duckdb.connect(str(GOLD_DB), read_only=True)
    except duckdb.IOException as e:
        raise SystemExit(f"Cannot open {GOLD_DB}: {e}\nClose any tool (DBeaver) that holds the file.")
