import duckdb
import pandas as pd
import pytest

from ml.db import SILVER
from ml.features import TARGET, build_loan_features


@pytest.fixture(scope="module")
def df():
    return build_loan_features()


def test_shape_and_label(df):
    assert len(df) == 682 and df.loan_id.is_unique
    assert df[TARGET].notna().all()
    assert round(df[TARGET].mean(), 3) == 0.111


def test_no_leakage_matches_independent_recompute(df):
    """Recompute last_balance and 6m income from silver using only trans_date < loan_date."""
    q = f"""
    select l.loan_id,
        arg_max(t.balance_after, (t.trans_date, t.trans_id)) as last_balance,
        coalesce(sum(t.amount) filter (where t.direction='credit' and t.operation <> 'interest_credit'
            and t.trans_date >= l.loan_date - interval 6 month), 0) as income_6m
    from '{(SILVER / "slv_loan.parquet").as_posix()}' l
    join '{(SILVER / "slv_trans.parquet").as_posix()}' t
      on t.account_id = l.account_id and t.trans_date < l.loan_date
    group by 1"""
    ref = duckdb.sql(q).df().set_index("loan_id")
    got = df.set_index("loan_id").loc[ref.index, ["last_balance", "income_6m"]].astype(float)
    pd.testing.assert_frame_equal(got, ref.astype(float), check_exact=False, rtol=1e-6)
