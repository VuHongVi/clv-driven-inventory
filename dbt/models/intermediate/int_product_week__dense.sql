-- One row per product and week from its first sale on, including weeks without a sale.
-- Without the empty weeks an average would only see the good weeks and overstate demand.
with sale as (

    select
        product_code,
        cast(date_trunc('week', invoiced_at) as date) as week_start_date,
        sum(quantity) as units
    from {{ ref('int_line__classified') }}
    where line_type = 'product_sale'
    group by 1, 2

),

first_week as (

    select product_code, min(week_start_date) as first_week_start
    from sale
    group by product_code

),

last_week as (

    select max(week_start_date) as last_week_start from sale

),

grid as (

    select
        first_week.product_code,
        cast(unnest(generate_series(
            first_week.first_week_start, last_week.last_week_start, interval 7 day
        )) as date) as week_start_date
    from first_week
    cross join last_week

)

select
    grid.product_code,
    grid.week_start_date,
    cast(row_number() over (partition by grid.product_code order by grid.week_start_date) as integer)
        as week_number,
    grid.week_start_date <= date '{{ var("last_complete_week") }}' as is_complete_week,
    cast(coalesce(sale.units, 0) as bigint) as units
from grid
left join sale
    on grid.product_code = sale.product_code
    and grid.week_start_date = sale.week_start_date
