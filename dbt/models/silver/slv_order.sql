-- Standing payment orders: purpose translated; empty / blank purpose becomes 'unknown'.
select
    cast(order_id   as integer)                 as order_id,
    cast(account_id as integer)                 as account_id,
    bank_to,
    account_to,
    cast(amount     as decimal(12, 2))          as amount,
    case trim(coalesce(k_symbol, ''))
        when 'POJISTNE' then 'insurance_payment'
        when 'SIPO'     then 'household_payment'
        when 'LEASING'  then 'leasing'
        when 'UVER'     then 'loan_payment'
        else 'unknown'
    end                                         as payment_purpose,
    _load_timestamp
from {{ source('bronze', 'order') }}
