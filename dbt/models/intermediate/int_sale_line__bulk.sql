{#- Is this line a bulk order? It is when it is larger than 8 weeks of normal sales of the product.

    "Normal" must not contain earlier bulk orders, and must not look into the future. So the average of
    the 26 weeks before is taken twice: once with every line, once without the lines the first pass
    flagged. The window is over the dense grid, so 26 rows are 26 calendar weeks. -#}
{%- set limits -%}
greatest({{ var('bulk_weeks') }} * normal_units, {{ var('bulk_min_units') }})
{%- endset -%}
{%- set before -%}
partition by product_code order by week_start_date
rows between {{ var('normal_window_weeks') }} preceding and 1 preceding
{%- endset -%}

with sale as (

    select
        line_id,
        product_code,
        cast(date_trunc('week', invoiced_at) as date) as week_start_date,
        quantity
    from {{ ref('int_line__classified') }}
    where line_type = 'product_sale'

),

first_reference as (

    select product_code, week_start_date, avg(units) over ({{ before }}) as normal_units, week_number
    from {{ ref('int_product_week__dense') }}

),

first_pass as (

    select
        sale.product_code,
        sale.week_start_date,
        sum(sale.quantity) as flagged_units
    from sale
    inner join first_reference using (product_code, week_start_date)
    where first_reference.week_number > 8
        and sale.quantity > {{ limits }}
    group by 1, 2

),

second_reference as (

    select
        grid.product_code,
        grid.week_start_date,
        grid.week_number,
        avg(grid.units - coalesce(first_pass.flagged_units, 0)) over ({{ before }}) as normal_units
    from {{ ref('int_product_week__dense') }} as grid
    left join first_pass using (product_code, week_start_date)

)

select
    sale.line_id,
    second_reference.normal_units as normal_weekly_units,
    -- A product needs eight weeks of history before a line can be called unusual.
    coalesce(second_reference.week_number > 8 and sale.quantity > {{ limits }}, false) as is_bulk_order
from sale
left join second_reference using (product_code, week_start_date)
