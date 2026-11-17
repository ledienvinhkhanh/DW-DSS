select
    row_number() over (order by a.account_id) as account_sk,
    a.account_id,
    d.district_sk,
    a.statement_frequency,
    a.open_date
from {{ ref('slv_account') }} a
left join {{ ref('dim_district') }} d using (district_id)
