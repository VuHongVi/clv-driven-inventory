-- A code that is neither a product nor in seed_service_codes needs a decision before it is counted.
select product_code, count(*) as n_lines, sum(amount_gbp) as amount_gbp
from {{ ref('int_line__classified') }}
where line_type = 'service_or_fee' and service_name is null
group by product_code
