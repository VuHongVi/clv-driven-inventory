-- Totals of the replay in pounds of stock and of lost sales, not in cost. Power BI turns them into cost,
-- so a reader can enter another margin, holding cost or lead time and see the best cover move.
select
    rule_key,
    cast(lead_time_weeks as integer) as lead_time_weeks,
    half_year,
    cover,
    cast(n_weeks as integer) as n_weeks,
    average_stock_gbp,
    lost_sales_gbp,
    wanted_sales_gbp
from {{ source('model_output', 'policy_replay') }}
