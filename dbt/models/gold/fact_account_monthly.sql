-- Grain: one row per account per month.
-- shortcut: only months with at least one transaction (sparse); densify with a month spine
-- and carry-forward balance if a model needs every month.
select
    a.account_sk,
    cast(strftime(date_trunc('month', t.trans_date), '%Y%m%d') as integer) as month_key,
    count(*)                                                          as n_transactions,
    coalesce(sum(t.amount) filter (where t.direction = 'credit'), 0)  as credit_amount,
    coalesce(sum(t.amount) filter (where t.direction = 'debit'), 0)   as debit_amount,
    sum(t.signed_amount)                                              as net_amount,
    min(t.balance_after)                                              as min_balance,
    max(t.balance_after)                                              as max_balance,
    arg_max(t.balance_after, (t.trans_date, t.trans_id))              as closing_balance
from {{ ref('slv_trans') }} t
left join {{ ref('dim_account') }} a on a.account_id = t.account_id
group by 1, 2
