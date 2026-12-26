-- One row per customer on the day after the data ends.
select
    customer_key,
    cast(n_orders as integer) as n_orders,
    sales_last_52w as sales_last_52w_gbp,
    usual_gap_weeks * 7 as usual_gap_days,
    cast(silent_weeks * 7 as integer) as silent_days,
    p_active,
    is_key as is_key_customer,
    is_on_call_list,
    cast(call_rank as integer) as call_rank,
    sales_at_risk as sales_at_risk_gbp
from {{ source('model_output', 'customer_state') }}
