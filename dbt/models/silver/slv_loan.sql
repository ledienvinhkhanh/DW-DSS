-- Loans: typed columns, status described, and the default label used by the scoring model.
--   A = finished, paid        B = finished, not paid
--   C = running, paying OK    D = running, in arrears
select
    cast(loan_id    as integer)                 as loan_id,
    cast(account_id as integer)                 as account_id,
    strptime(date, '%y%m%d')::date              as loan_date,
    cast(amount     as decimal(12, 2))          as amount,
    cast(duration   as integer)                 as duration_months,
    cast(payments   as decimal(12, 2))          as monthly_payment,
    status,
    case status
        when 'A' then 'finished_paid'
        when 'B' then 'finished_not_paid'
        when 'C' then 'running_ok'
        when 'D' then 'running_in_arrears'
    end                                         as status_description,
    status in ('C', 'D')                        as is_running,
    status in ('B', 'D')                        as is_default,
    _load_timestamp
from {{ source('bronze', 'loan') }}
