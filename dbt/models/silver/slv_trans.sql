-- Transactions (~1.06 million rows).
--   * type: PRIJEM = credit, VYDAJ = debit, VYBER (withdrawal, 16,666 rows) is also a debit.
--   * operation is empty for 183,114 rows: exactly the interest credits (k_symbol = 'UROK').
--   * k_symbol has both '' and ' ' for "no purpose": both become 'unknown'.
--   * signed_amount: + for money in, - for money out (used for monthly cash-flow aggregates).
with base as (
    select
        cast(trans_id   as integer)             as trans_id,
        cast(account_id as integer)             as account_id,
        strptime(date, '%y%m%d')::date          as trans_date,
        type                                    as type_raw,
        operation                               as operation_raw,
        trim(coalesce(k_symbol, ''))            as k_symbol_raw,
        cast(amount  as decimal(12, 2))         as amount,
        cast(balance as decimal(12, 2))         as balance_after,
        nullif(trim(bank), '')                  as partner_bank,
        nullif(trim(account), '')               as partner_account,
        _load_timestamp
    from {{ source('bronze', 'trans') }}
)
select
    trans_id,
    account_id,
    trans_date,
    case when type_raw = 'PRIJEM' then 'credit' else 'debit' end   as direction,
    case
        when operation_raw = 'VYBER KARTOU'   then 'card_withdrawal'
        when operation_raw = 'VKLAD'          then 'cash_deposit'
        when operation_raw = 'PREVOD Z UCTU'  then 'collection_from_other_bank'
        when operation_raw = 'VYBER'          then 'cash_withdrawal'
        when operation_raw = 'PREVOD NA UCET' then 'remittance_to_other_bank'
        when operation_raw is null and k_symbol_raw = 'UROK' then 'interest_credit'
        else 'unknown'
    end                                                            as operation,
    case k_symbol_raw
        when 'POJISTNE'   then 'insurance_payment'
        when 'SLUZBY'     then 'statement_fee'
        when 'UROK'       then 'interest_credited'
        when 'SANKC. UROK' then 'sanction_interest'
        when 'SIPO'       then 'household_payment'
        when 'DUCHOD'     then 'pension'
        when 'UVER'       then 'loan_payment'
        else 'unknown'
    end                                                            as purpose,
    amount,
    case when type_raw = 'PRIJEM' then amount else -amount end     as signed_amount,
    balance_after,
    partner_bank,
    partner_account,
    _load_timestamp
from base
