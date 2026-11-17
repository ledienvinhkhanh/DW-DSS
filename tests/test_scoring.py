import pandas as pd

from ml.features import OUT
from ml.score import score_loan


def test_score_loan_returns_valid_pd_band_reasons():
    df = pd.read_parquet(OUT).head(20)
    res = score_loan(df)
    assert len(res) == 20
    for r in res:
        assert 0 <= r["pd"] <= 1 and r["band"] in "ABCDE" and len(r["top_reasons"]) == 3
