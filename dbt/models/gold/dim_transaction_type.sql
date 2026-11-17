-- One row per distinct (direction, operation, purpose) combination.
select
    row_number() over (order by direction, operation, purpose) as transaction_type_sk,
    direction, operation, purpose
from (select distinct direction, operation, purpose from {{ ref('slv_trans') }})
