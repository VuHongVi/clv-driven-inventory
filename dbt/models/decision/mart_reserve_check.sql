select
    cast(reserve_weeks as integer) as reserve_weeks,
    average_stock_gbp,
    lost_sales_key_gbp,
    lost_sales_other_gbp,
    yearly_cost_gbp
from {{ source('model_output', 'reserve_check') }}
