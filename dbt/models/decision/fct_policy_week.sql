select
    rule_key,
    cast(week_start_date as date) as week_start_date,
    stock_gbp,
    lost_sales_gbp
from {{ source('model_output', 'policy_week') }}
