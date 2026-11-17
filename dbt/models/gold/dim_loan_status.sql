select
    row_number() over (order by status) as loan_status_sk,
    status, status_description, is_running, is_default
from (select distinct status, status_description, is_running, is_default from {{ ref('slv_loan') }})
