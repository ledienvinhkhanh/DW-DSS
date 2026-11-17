-- SCD Type 2: one row per client version (valid_from / valid_to / is_current).
-- shortcut: Berka is a single snapshot with no change history, so every client has exactly one
-- version (valid_from = first account opening); upgrade to a dbt snapshot when real changes arrive.
with owner_since as (
    select di.client_id, min(a.open_date) as valid_from
    from {{ ref('slv_disp') }} di
    join {{ ref('slv_account') }} a using (account_id)
    group by 1
)
select
    row_number() over (order by c.client_id, o.valid_from) as client_sk,
    c.client_id,
    c.gender,
    c.birth_date,
    d.district_sk,
    o.valid_from,
    date '9999-12-31' as valid_to,
    true              as is_current
from {{ ref('slv_client') }} c
join owner_since o using (client_id)
left join {{ ref('dim_district') }} d using (district_id)
