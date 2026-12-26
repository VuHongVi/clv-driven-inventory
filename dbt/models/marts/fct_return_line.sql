-- Grain: one line of a credit note for a product. Units and value are positive.
select
    line.line_id,
    line.date_day,
    line.product_code as product_key,
    coalesce(line.customer_id, 'unknown') as customer_key,
    -line.quantity as units,
    -line.amount_gbp as returned_gbp,
    coalesce(matched.match_kind, 'no_sale_found') as match_kind,
    matched.days_after_sale
from {{ ref('int_line__classified') }} as line
inner join {{ ref('dim_product') }} as product on line.product_code = product.product_key
left join {{ ref('int_credit_note__matched') }} as matched on line.line_id = matched.credit_line_id
where line.line_type = 'return'
