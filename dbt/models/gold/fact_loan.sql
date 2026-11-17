-- Grain: one row per loan. default_label is the model target (1 = status B or D).
with owner as (
    select account_id, client_id from {{ ref('slv_disp') }} where disp_type = 'owner'
)
select
    l.loan_id,
    a.account_sk,
    c.client_sk,
    a.district_sk,
    cast(strftime(l.loan_date, '%Y%m%d') as integer) as loan_date_key,
    s.loan_status_sk,
    l.amount,
    l.duration_months,
    l.monthly_payment,
    cast(l.is_default as integer) as default_label,
    l.is_running
from {{ ref('slv_loan') }} l
left join {{ ref('dim_account') }} a on a.account_id = l.account_id
left join owner o on o.account_id = l.account_id
left join {{ ref('dim_client') }} c
    on c.client_id = o.client_id and l.loan_date between c.valid_from and c.valid_to
left join {{ ref('dim_loan_status') }} s on s.status = l.status
