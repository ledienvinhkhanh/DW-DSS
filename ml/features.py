"""One row per loan, features built ONLY from data strictly before loan_date (no leakage).

Run: python3 -m ml.features   -> ml/features/loan_features.parquet
"""
from ml.db import ROOT, SILVER, connect

OUT = ROOT / "ml" / "features" / "loan_features.parquet"
WINDOWS = (3, 6, 12)  # months before loan_date

TARGET = "default_label"
ID_COLS = ["loan_id"]


def _window_sql(w: int) -> str:
    def f(extra=""):
        return f"filter (where d >= loan_date - interval {w} month{extra})"
    return f"""
        count(*) {f()} as n_txn_{w}m,
        coalesce(sum(amount) {f(" and operation <> 'interest_credit' and direction = 'credit'")}, 0) as income_{w}m,
        coalesce(sum(amount) {f(" and direction = 'debit'")}, 0) as expense_{w}m,
        avg(balance_after) {f()} as avg_balance_{w}m,
        min(balance_after) {f()} as min_balance_{w}m,
        max(balance_after) {f()} as max_balance_{w}m,
        stddev(balance_after) {f()} as std_balance_{w}m,
        avg((balance_after < 0)::int) {f()} as neg_balance_share_{w}m,
        avg((operation = 'cash_withdrawal')::int) {f()} as cash_wd_share_{w}m,
        count(distinct partner_account) {f()} as n_partners_{w}m"""


def build_loan_features():
    windows = ",".join(_window_sql(w) for w in WINDOWS)
    sql = f"""
    with L as (
        select l.*, strptime(cast(loan_date_key as varchar), '%Y%m%d')::date as loan_date
        from fact_loan l
    ),
    T as (
        select L.loan_id, L.loan_date, t.trans_id, t.amount, t.balance_after, t.partner_account,
               tt.direction, tt.operation,
               strptime(cast(t.date_key as varchar), '%Y%m%d')::date as d
        from L
        join fact_transaction t using (account_sk)
        join dim_transaction_type tt using (transaction_type_sk)
        where strptime(cast(t.date_key as varchar), '%Y%m%d')::date < L.loan_date  -- no leakage
    ),
    agg as (
        select loan_id, {windows},
            arg_max(balance_after, (d, trans_id)) as last_balance,
            coalesce(sum(amount) filter (where d >= loan_date - interval 12 month
                and d < loan_date - interval 6 month
                and direction = 'credit' and operation <> 'interest_credit'), 0) as income_prev6m,
            regr_slope(balance_after, epoch(d)) filter (where d >= loan_date - interval 6 month) * 86400 * 30
                as balance_slope_6m
        from T group by loan_id
    ),
    cards as (
        select di.account_id, min(c.issue_date) as first_card
        from read_parquet('{(SILVER / 'slv_card.parquet').as_posix()}') c
        join read_parquet('{(SILVER / 'slv_disp.parquet').as_posix()}') di using (disp_id)
        group by 1
    ),
    orders as (  -- loan_payment orders are excluded: they are the repayment of loans (leakage)
        select account_id, count(*) as n_standing_orders
        from read_parquet('{(SILVER / 'slv_order.parquet').as_posix()}')
        where payment_purpose <> 'loan_payment' group by 1
    )
    select
        L.loan_id, L.default_label,
        L.amount, L.duration_months, L.monthly_payment,
        L.monthly_payment * L.duration_months / L.amount as total_cost_ratio,
        year(L.loan_date) as loan_year,
        date_diff('year', c.birth_date, L.loan_date) as client_age,
        (c.gender = 'F')::int as is_female,
        a.statement_frequency,
        date_diff('day', a.open_date, L.loan_date) as account_age_days,
        d.avg_salary, d.unemployment_rate_1996, d.urban_ratio_pct, d.entrepreneurs_per_1000, d.inhabitants,
        d.crimes_1996 * 1000.0 / d.inhabitants as crimes_per_1000,
        coalesce(cd.first_card < L.loan_date, false)::int as has_card_account,
        coalesce(o.n_standing_orders, 0) as n_standing_orders,
        {", ".join(f"coalesce(g.n_txn_{w}m, 0) as n_txn_{w}m" for w in WINDOWS)},
        g.* exclude (loan_id, {", ".join(f"n_txn_{w}m" for w in WINDOWS)}),
        {", ".join(f"date_diff('day', a.open_date, L.loan_date) >= {30 * w} as has_history_{w}m" for w in WINDOWS)},
        g.income_6m / 6 as avg_monthly_income_6m,
        g.expense_6m / 6 as avg_monthly_expense_6m,
        L.monthly_payment / nullif(g.income_6m / 6, 0) as payment_to_income,
        g.last_balance / L.amount as balance_to_loan,
        (g.income_6m - g.expense_6m) / nullif(g.income_6m, 0) as savings_rate_6m,
        g.income_6m / nullif(g.income_prev6m, 0) as income_change_6m
    from L
    join dim_account a using (account_sk)
    join dim_client c using (client_sk)
    join dim_district d on d.district_sk = L.district_sk
    left join agg g using (loan_id)
    left join cards cd on cd.account_id = a.account_id
    left join orders o on o.account_id = a.account_id
    order by L.loan_id
    """
    con = connect()
    try:
        df = con.sql(sql).df()
    finally:
        con.close()
    df["statement_frequency"] = df["statement_frequency"].astype("category")
    return df


if __name__ == "__main__":
    df = build_loan_features()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT, index=False)
    print(f"{len(df)} loans, {df.shape[1]} columns, default rate {df[TARGET].mean():.3f} -> {OUT}")
