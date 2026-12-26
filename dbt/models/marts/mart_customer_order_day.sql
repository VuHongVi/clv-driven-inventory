-- Grain: customer x day with an order. The only customer table that the Python model reads.
select
    customer_key,
    date_day,
    sum(sales_gbp) as sales_gbp
from {{ ref('fct_order_line') }}
where customer_key <> 'unknown'
group by customer_key, date_day
order by customer_key, date_day
