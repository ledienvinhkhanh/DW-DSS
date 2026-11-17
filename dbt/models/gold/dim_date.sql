-- Calendar dimension. Range covers transactions (1993-98) and loan end dates (up to ~2003).
select
    cast(strftime(d, '%Y%m%d') as integer) as date_key,
    d::date                                as full_date,
    year(d)                                as year,
    quarter(d)                             as quarter,
    month(d)                               as month,
    strftime(d, '%B')                      as month_name,
    strftime(d, '%Y-%m')                   as year_month,
    day(d)                                 as day,
    isodow(d)                              as day_of_week,
    isodow(d) >= 6                         as is_weekend
from generate_series(date '1993-01-01', date '2003-12-31', interval 1 day) t(d)
