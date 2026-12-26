-- The weekly demand that drives the stock rule must contain exactly the units on the order lines.
with weekly as (

    select sum(regular_units + bulk_units) as units, sum(regular_sales_gbp + bulk_sales_gbp) as sales_gbp
    from {{ ref('fct_product_week') }}

),

lines as (

    select sum(units) as units, sum(sales_gbp) as sales_gbp
    from {{ ref('fct_order_line') }}
    where date_day < date '{{ var("last_complete_week") }}' + 7

)

select *
from weekly, lines
where weekly.units <> lines.units or abs(weekly.sales_gbp - lines.sales_gbp) > 0.01
