-- Grain: one row per transaction.
select
    t.trans_id,
    a.account_sk,
    cast(strftime(t.trans_date, '%Y%m%d') as integer) as date_key,
    tt.transaction_type_sk,
    t.amount,
    t.signed_amount,
    t.balance_after,
    t.partner_bank,
    t.partner_account
from {{ ref('slv_trans') }} t
left join {{ ref('dim_account') }} a on a.account_id = t.account_id
left join {{ ref('dim_transaction_type') }} tt
    on  tt.direction = t.direction
    and tt.operation is not distinct from t.operation
    and tt.purpose   is not distinct from t.purpose
