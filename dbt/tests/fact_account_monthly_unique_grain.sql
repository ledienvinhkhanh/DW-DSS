-- Fails if an (account, month) pair appears more than once.
select account_sk, month_key from {{ ref('fact_account_monthly') }}
group by 1, 2 having count(*) > 1
