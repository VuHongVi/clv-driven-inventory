-- One row per product code in the workbook, also when it only appears in returns or stock counts, so
-- that no fact loses a row. A code can have several names over time: the one used on most lines wins,
-- and the most recent one breaks a tie.
with line as (

    select * from {{ ref('int_line__classified') }}
    where line_type <> 'service_or_fee'

),

sale as (

    select * from line where line_type = 'product_sale'

),

last_day as (

    select max(date_day) as date_day from sale

),

-- Staff notes sit in the same column as product names, but only on lines without a price.
name as (

    select product_code, description
    from line
    where description is not null and unit_price > 0
    group by product_code, description
    qualify row_number() over (
        partition by product_code order by count(*) desc, max(invoiced_at) desc, description
    ) = 1

),

last_year as (

    select
        sale.product_code,
        sum(sale.amount_gbp) as sales_last_52w_gbp,
        count(distinct sale.customer_id) as n_customers_last_52w
    from sale
    cross join last_day
    where sale.date_day > last_day.date_day - 364
    group by sale.product_code

),

-- Share of sales of all products that sell at least as well, for the ABC class.
ranked as (

    select
        product_code,
        sum(sales_last_52w_gbp) over (order by sales_last_52w_gbp desc, product_code)
        / sum(sales_last_52w_gbp) over () as cumulative_share
    from last_year

),

overall as (

    select
        product_code,
        min(date_day) as first_sale_date,
        max(date_day) as last_sale_date,
        median(unit_price) as median_price_gbp
    from sale
    group by product_code

)

select
    code.product_code as product_key,
    coalesce(upper(left(name.description, 1)) || lower(substr(name.description, 2)), 'Unnamed product')
        as product_name,
    overall.first_sale_date,
    overall.last_sale_date,
    overall.median_price_gbp,
    coalesce(last_year.sales_last_52w_gbp, 0) as sales_last_52w_gbp,
    coalesce(last_year.n_customers_last_52w, 0) as n_customers_last_52w,
    case
        when ranked.cumulative_share <= 0.80 then 'A'
        when ranked.cumulative_share <= 0.95 then 'B'
        when ranked.cumulative_share is not null then 'C'
        else 'Not sold in 52 weeks'
    end as abc_class
from (select distinct product_code from line) as code
left join name on code.product_code = name.product_code
left join overall on code.product_code = overall.product_code
left join last_year on code.product_code = last_year.product_code
left join ranked on code.product_code = ranked.product_code
