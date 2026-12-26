-- The rows removed from the second sheet must all exist, line by line, in the first sheet.
{%- set columns = 'invoice_no, product_code, description, quantity, unit_price, invoiced_at, customer_id, country' %}

select {{ columns }} from {{ ref('stg_retail__line') }} where is_repeated_export
except all
select {{ columns }} from {{ ref('stg_retail__line') }} where sheet_name = 'Year 2009-2010'
