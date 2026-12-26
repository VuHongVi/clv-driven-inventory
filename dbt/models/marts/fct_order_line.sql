-- Grain: one line of a product sale that was not undone within a day.
select
    line.line_id,
    line.invoice_no,
    line.date_day,
    line.product_code as product_key,
    coalesce(line.customer_id, 'unknown') as customer_key,
    line.country as country_key,
    line.quantity as units,
    line.unit_price as unit_price_gbp,
    line.amount_gbp as sales_gbp,
    bulk.is_bulk_order
from {{ ref('int_line__classified') }} as line
inner join {{ ref('int_sale_line__bulk') }} as bulk on line.line_id = bulk.line_id
where line.line_type = 'product_sale'
order by line.date_day, line.product_code
