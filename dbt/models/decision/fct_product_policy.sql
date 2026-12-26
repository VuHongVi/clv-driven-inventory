select
    product_key,
    rule_key,
    average_stock_gbp,
    lost_sales_gbp_per_year
from {{ source('model_output', 'product_policy') }}
