-- An undone order and its credit note must have opposite quantities, one credit note per order.
select product_code, customer_id, sum(quantity) as units, count(*) as n_lines
from {{ ref('int_line__classified') }}
where line_type = 'undone_order'
group by product_code, customer_id
having sum(quantity) <> 0 or count(*) % 2 <> 0
