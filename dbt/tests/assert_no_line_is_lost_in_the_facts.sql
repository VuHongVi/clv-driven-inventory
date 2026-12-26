-- Every classified line must arrive in exactly one fact table.
with expected as (

    select
        count(*) filter (where line_type = 'product_sale') as n_sales,
        count(*) filter (where line_type = 'return') as n_returns,
        count(*) filter (where line_type in ('stock_write_off', 'stock_found')) as n_adjustments
    from {{ ref('int_line__classified') }}

)

select *
from expected
where n_sales <> (select count(*) from {{ ref('fct_order_line') }})
    or n_returns <> (select count(*) from {{ ref('fct_return_line') }})
    or n_adjustments <> (select count(*) from {{ ref('fct_stock_adjustment') }})
