select
    row_number() over (order by district_id) as district_sk,
    * exclude (_load_timestamp)
from {{ ref('slv_district') }}
