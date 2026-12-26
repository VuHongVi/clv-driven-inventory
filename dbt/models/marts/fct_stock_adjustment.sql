-- Grain: one stock correction booked as an invoice line without a price.
select
    line.line_id,
    line.date_day,
    line.product_code as product_key,
    line.quantity as units,
    line.quantity * product.median_price_gbp as value_at_selling_price_gbp,
    case when line.line_type = 'stock_found' then 'Stock found' else line.write_off_reason end as reason,
    line.is_confirmed_loss,
    line.description as staff_note
from {{ ref('int_line__classified') }} as line
inner join {{ ref('dim_product') }} as product on line.product_code = product.product_key
where line.line_type in ('stock_write_off', 'stock_found')
