-- Dispositions: link between clients and accounts, with the client's role.
select
    cast(disp_id    as integer) as disp_id,
    cast(client_id  as integer) as client_id,
    cast(account_id as integer) as account_id,
    lower(type)                 as disp_type,   -- owner | disponent
    _load_timestamp
from {{ source('bronze', 'disp') }}
