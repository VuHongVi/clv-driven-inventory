-- Every defect found in the workbook: how often, what was done, and which test guards it.
with raw_line as (

    select * from {{ ref('stg_retail__line') }}

),

line as (

    select * from {{ ref('int_line__classified') }}

),

-- Lines that are identical in every column. They look like duplicates but are repeated scans: 7 in 10
-- have a quantity of 1, and the same products also appear twice with different quantities.
identical as (

    select sum(n_lines - 1) as n_extra
    from (
        select count(*) as n_lines
        from raw_line
        where not is_repeated_export
        group by invoice_no, product_code, description, quantity, unit_price, invoiced_at, customer_id
    ) as grouped

),

several_names as (

    select count(*) as n_products
    from (
        select product_code
        from line
        where line_type = 'product_sale'
        group by product_code
        having count(distinct description) > 1
    ) as grouped

)

select 1 as issue_sort, 'The second sheet repeats nine days of the first' as issue,
    (select count(*) from raw_line where is_repeated_export) as n_affected, 'rows' as unit,
    'Removed. Every removed row exists in the first sheet' as treatment,
    'assert_repeated_export_is_identical' as guarded_by
union all
select 2, 'Orders cancelled within 24 hours, two of them for more than 70,000 units',
    (select count(*) from line where line_type = 'undone_order'), 'rows',
    'Order and credit note both removed from sales and returns', 'assert_undone_orders_cancel_out'
union all
select 3, 'Stock counts booked as invoices with a price of zero',
    (select count(*) from line where line_type in ('stock_write_off', 'stock_found')), 'rows',
    'Moved to their own table', 'assert_every_line_is_accounted_for'
union all
select 4, 'Write-offs without a reason',
    (select count(*) from line where write_off_reason = 'No reason given'), 'rows',
    'Reported as they are. The warehouse has to fix this at the source', 'not_null on reason'
union all
select 5, 'Postage, fees and corrections mixed with products',
    (select count(*) from line where line_type = 'service_or_fee'), 'rows',
    'Separated through a list of known codes. A new code stops the build', 'assert_every_service_code_is_known'
union all
select 6, 'Sales without a customer number',
    (select count(*) from line where line_type = 'product_sale' and customer_id is null), 'rows',
    'Kept in sales and stock, left out of customer analysis', 'relationships to dim_customer'
union all
select 7, 'Identical lines on one invoice',
    (select n_extra from identical), 'rows',
    'Kept: they are repeated scans, not duplicates', 'assert_every_line_is_accounted_for'
union all
select 8, 'Products with more than one name', (select n_products from several_names), 'products',
    'The name used most often', 'unique on dim_product.product_key'
union all
select 9, 'Bulk orders larger than eight weeks of normal sales',
    (select count(*) from {{ ref('int_sale_line__bulk') }} where is_bulk_order), 'rows',
    'Flagged and kept apart from regular demand', 'unit test flags_bulk_orders_without_looking_ahead'
