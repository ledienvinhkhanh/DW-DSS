-- Cards: issue date has a " 00:00:00" suffix; keep only the YYMMDD part.
select
    cast(card_id as integer)                          as card_id,
    cast(disp_id as integer)                          as disp_id,
    type                                              as card_type,   -- junior | classic | gold
    strptime(substr(issued, 1, 6), '%y%m%d')::date    as issue_date,
    _load_timestamp
from {{ source('bronze', 'card') }}
