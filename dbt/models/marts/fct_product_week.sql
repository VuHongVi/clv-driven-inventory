-- Grain: product x complete week from the first sale on, including weeks without a sale.
-- Regular and bulk units are kept apart because only regular demand should be served from the shelf.
with sale as (

    select
        product_key,
        cast(date_trunc('week', date_day) as date) as week_start_date,
        sum(units) filter (where not is_bulk_order) as regular_units,
        sum(units) filter (where is_bulk_order) as bulk_units,
        sum(sales_gbp) filter (where not is_bulk_order) as regular_sales_gbp,
        sum(sales_gbp) filter (where is_bulk_order) as bulk_sales_gbp
    from {{ ref('fct_order_line') }}
    group by 1, 2

)

select
    grid.product_code as product_key,
    grid.week_start_date,
    grid.week_number,
    cast(coalesce(sale.regular_units, 0) as bigint) as regular_units,
    cast(coalesce(sale.bulk_units, 0) as bigint) as bulk_units,
    coalesce(sale.regular_sales_gbp, 0) as regular_sales_gbp,
    coalesce(sale.bulk_sales_gbp, 0) as bulk_sales_gbp
from {{ ref('int_product_week__dense') }} as grid
left join sale
    on grid.product_code = sale.product_key
    and grid.week_start_date = sale.week_start_date
where grid.is_complete_week
order by grid.product_code, grid.week_start_date
