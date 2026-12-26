-- Grain: customer x month from the first order on, including months without an order. The empty months
-- are the point: a customer who stops leaves no row in the sales data.
{%- set quiet_months = 3 %}

with orders as (

    select
        customer_key,
        cast(date_trunc('month', date_day) as date) as month_start_date,
        count(distinct date_day) as n_orders,
        sum(sales_gbp) as sales_gbp
    from {{ ref('fct_order_line') }}
    where customer_key <> 'unknown'
    group by 1, 2

),

grid as (

    select
        customer.customer_key,
        cast(date_trunc('month', customer.first_order_date) as date) as cohort_month,
        calendar.month_start_date
    from {{ ref('dim_customer') }} as customer
    inner join (select distinct month_start_date from {{ ref('dim_date') }}) as calendar
        on calendar.month_start_date >= date_trunc('month', customer.first_order_date)
    where customer.customer_key <> 'unknown'

),

history as (

    select
        grid.customer_key,
        grid.cohort_month,
        grid.month_start_date,
        coalesce(orders.n_orders, 0) as n_orders,
        coalesce(orders.sales_gbp, 0) as sales_gbp,
        max(case when orders.n_orders > 0 then grid.month_start_date end) over (
            partition by grid.customer_key order by grid.month_start_date
            rows between unbounded preceding and 1 preceding
        ) as previous_order_month
    from grid
    left join orders
        on grid.customer_key = orders.customer_key
        and grid.month_start_date = orders.month_start_date

)

select
    customer_key,
    month_start_date,
    cohort_month,
    cast(date_diff('month', cohort_month, month_start_date) as integer) as months_since_first_order,
    n_orders,
    sales_gbp,
    case
        when previous_order_month is null then 'New'
        when n_orders > 0
            and date_diff('month', previous_order_month, month_start_date) > {{ quiet_months }} then 'Won back'
        when n_orders > 0 then 'Returning'
        when date_diff('month', previous_order_month, month_start_date) <= {{ quiet_months }} then 'Quiet'
        else 'Away'
    end as customer_status
from history
