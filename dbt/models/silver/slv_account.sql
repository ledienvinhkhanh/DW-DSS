-- Accounts: typed columns, opening date as DATE, statement frequency translated.
select
    cast(account_id  as integer)                as account_id,
    cast(district_id as integer)                as district_id,
    case frequency
        when 'POPLATEK MESICNE'   then 'monthly'
        when 'POPLATEK TYDNE'     then 'weekly'
        when 'POPLATEK PO OBRATU' then 'after_transaction'
        else 'unknown'
    end                                         as statement_frequency,
    strptime(date, '%y%m%d')::date              as open_date,
    _load_timestamp
from {{ source('bronze', 'account') }}
