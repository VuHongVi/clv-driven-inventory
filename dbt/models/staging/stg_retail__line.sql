-- One row per invoice line of the workbook, typed and renamed. Nothing is removed here.
with source as (

    select * from {{ source('raw', 'online_retail_line') }}

),

typed as (

    select
        -- Sheet and row number: every figure can be traced back to one cell of the workbook.
        right(sheet_name, 9) || '/' || lpad(cast(row_number as varchar), 6, '0') as line_id,
        sheet_name,
        invoice as invoice_no,
        left(invoice, 1) = 'C' as is_credit_note,
        upper(trim(stock_code)) as product_code,
        nullif(trim(description), '') as description,
        cast(quantity as integer) as quantity,
        cast(price as double) as unit_price,
        cast(quantity as integer) * cast(price as double) as amount_gbp,
        cast(invoice_date as timestamp) as invoiced_at,
        cast(cast(cast(customer_id as double) as integer) as varchar) as customer_id,
        trim(country) as country
    from source

),

first_sheet as (

    select max(invoiced_at) as ends_at
    from typed
    where sheet_name = 'Year 2009-2010'

)

select
    typed.*,
    regexp_matches(typed.product_code, '^([0-9]{5}[A-Z]{0,2}|DCGS[0-9A-Z]+|PADS|SP1002)$') as is_product,
    -- The second sheet starts nine days before the first one ends and repeats those days.
    typed.sheet_name = 'Year 2010-2011' and typed.invoiced_at <= first_sheet.ends_at as is_repeated_export
from typed
cross join first_sheet
