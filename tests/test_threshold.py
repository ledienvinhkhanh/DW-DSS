from ml.score import score_loan
from ml.threshold import MAX_DEFAULT_RATE, load_loans, optimise
import pandas as pd
from ml.features import OUT


def test_threshold_beats_approve_all_and_respects_cap():
    r = optimise(load_loans())
    assert r["profit_max"]["profit"] >= r["approve_all_profit"]
    assert r["constrained"]["default_rate"] <= MAX_DEFAULT_RATE


def test_decision_follows_threshold():
    df = pd.read_parquet(OUT).head(10)
    assert all(r["decision"] == "reject" for r in score_loan(df, threshold=0.0))
    assert all(r["decision"] == "approve" for r in score_loan(df, threshold=1.01))
