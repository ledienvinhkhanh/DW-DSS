-- Clients: decode birth_number (YYMMDD; for women the month is increased by 50)
-- into birth_date and gender. All clients were born between 1911 and 1987, so year = 1900 + YY.
with parsed as (
    select
        cast(client_id   as integer)                     as client_id,
        cast(district_id as integer)                     as district_id,
        birth_number,
        1900 + cast(substr(birth_number, 1, 2) as integer) as yy,
        cast(substr(birth_number, 3, 2) as integer)        as mm_raw,
        cast(substr(birth_number, 5, 2) as integer)        as dd,
        _load_timestamp
    from {{ source('bronze', 'client') }}
)
select
    client_id,
    district_id,
    make_date(yy, case when mm_raw > 50 then mm_raw - 50 else mm_raw end, dd) as birth_date,
    case when mm_raw > 50 then 'F' else 'M' end                               as gender,
    _load_timestamp
from parsed
