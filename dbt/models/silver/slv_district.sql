-- Districts: rename A1..A16 to meaningful names.
-- District 69 (Jesenik) has '?' for 1995 unemployment (A12) and 1995 crimes (A15):
-- they are filled with the 1996 values (A13, A16) and flagged.
select
    cast(A1  as integer)                                        as district_id,
    A2                                                          as district_name,
    A3                                                          as region,
    cast(A4  as integer)                                        as inhabitants,
    cast(A5  as integer)                                        as municipalities_lt_500,
    cast(A6  as integer)                                        as municipalities_500_1999,
    cast(A7  as integer)                                        as municipalities_2000_9999,
    cast(A8  as integer)                                        as municipalities_ge_10000,
    cast(A9  as integer)                                        as cities,
    cast(A10 as double)                                         as urban_ratio_pct,
    cast(A11 as integer)                                        as avg_salary,
    coalesce(try_cast(A12 as double), cast(A13 as double))      as unemployment_rate_1995,
    cast(A13 as double)                                         as unemployment_rate_1996,
    cast(A14 as integer)                                        as entrepreneurs_per_1000,
    coalesce(try_cast(A15 as integer), cast(A16 as integer))    as crimes_1995,
    cast(A16 as integer)                                        as crimes_1996,
    (try_cast(A12 as double) is null or try_cast(A15 as integer) is null) as has_imputed_values,
    _load_timestamp
from {{ source('bronze', 'district') }}
