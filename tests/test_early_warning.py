from ml.early_warning import LABEL, build_ew_features
from ml.score import early_warning_table


def test_ew_features_cover_running_loans():
    df = build_ew_features()
    assert len(df) == 448 and df.loan_id.is_unique
    assert df[LABEL].sum() == 45  # status D
    assert df.last_balance.notna().all()


def test_watchlist_lights():
    w = early_warning_table()
    assert len(w) == 448 and set(w.light) == {"red", "amber", "green"}
    assert w.ew_score.between(0, 1).all()
