-- One row per customer, plus one row for the sales whose customer is not recorded.
-- An order is a day on which the customer bought: several invoices on one day are one order.
-- Some customers only return goods they bought before the data starts. They have zero orders.
with sale as (

    select * from {{ ref('int_line__classified') }}
    where line_type = 'product_sale'

),

last_day as (

    select max(date_day) as date_day from sale

),

buyer as (

    select
        sale.customer_id,
        min(sale.date_day) as first_order_date,
        max(sale.date_day) as last_order_date,
        count(distinct sale.date_day) as n_orders,
        sum(sale.amount_gbp) as sales_gbp,
        coalesce(sum(sale.amount_gbp) filter (where sale.date_day > last_day.date_day - 364), 0)
            as sales_last_52w_gbp
    from sale
    cross join last_day
    where sale.customer_id is not null
    group by sale.customer_id

),

customer as (

    select
        line.customer_id,
        arg_max(line.country, line.invoiced_at) as country,
        any_value(buyer.first_order_date) as first_order_date,
        any_value(buyer.last_order_date) as last_order_date,
        coalesce(any_value(buyer.n_orders), 0) as n_orders,
        coalesce(any_value(buyer.sales_gbp), 0) as sales_gbp,
        coalesce(any_value(buyer.sales_last_52w_gbp), 0) as sales_last_52w_gbp
    from {{ ref('int_line__classified') }} as line
    left join buyer on line.customer_id = buyer.customer_id
    where line.line_type in ('product_sale', 'return')
        and line.customer_id is not null
    group by line.customer_id

),

ranked as (

    select customer_id, percent_rank() over (order by sales_last_52w_gbp desc) as sales_rank
    from customer
    where sales_last_52w_gbp > 0

)

select
    customer.customer_id as customer_key,
    'Customer ' || customer.customer_id as customer_label,
    customer.country as country_key,
    customer.first_order_date,
    customer.last_order_date,
    customer.n_orders,
    customer.sales_gbp,
    customer.sales_last_52w_gbp,
    case
        when ranked.sales_rank < 0.2 then 'Key customer'
        when ranked.sales_rank is not null then 'Other active customer'
        else 'No order in 52 weeks'
    end as value_tier
from customer
left join ranked on customer.customer_id = ranked.customer_id

union all

select
    'unknown',
    'Not recorded',
    'Unspecified',
    null,
    null,
    count(distinct sale.date_day),
    sum(sale.amount_gbp),
    sum(sale.amount_gbp) filter (where sale.date_day > last_day.date_day - 364),
    'Not recorded'
from sale
cross join last_day
where sale.customer_id is null
