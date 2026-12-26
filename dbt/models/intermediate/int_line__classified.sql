-- What does each line mean? The workbook mixes sales with postage, fees, stock counts and corrections.
with line as (

    select * from {{ ref('stg_retail__line') }}
    where not is_repeated_export

),

undone as (

    select credit_line_id as line_id from {{ ref('int_credit_note__matched') }} where match_kind = 'undone'
    union all
    select sale_line_id as line_id from {{ ref('int_credit_note__matched') }} where match_kind = 'undone'

),

service as (

    select line.line_id, min(code.service_name) as service_name
    from line
    inner join {{ ref('seed_service_codes') }} as code
        on regexp_matches(line.product_code, code.code_pattern)
    where not line.is_product
    group by line.line_id

),

-- The note on a write-off is free text. The first pattern that matches gives the reason.
reason as (

    select line.line_id, rule.write_off_reason, rule.is_confirmed_loss
    from line
    inner join {{ ref('seed_write_off_reasons') }} as rule
        on regexp_matches(lower(line.description), rule.text_pattern)
    where line.is_product and line.unit_price = 0 and line.quantity < 0
    qualify row_number() over (partition by line.line_id order by rule.reason_sort) = 1

)

select
    line.line_id,
    line.invoice_no,
    line.product_code,
    line.description,
    line.customer_id,
    line.country,
    line.invoiced_at,
    cast(line.invoiced_at as date) as date_day,
    line.quantity,
    line.unit_price,
    line.amount_gbp,
    case
        when undone.line_id is not null then 'undone_order'
        when not line.is_product then 'service_or_fee'
        when line.unit_price = 0 and line.quantity < 0 then 'stock_write_off'
        when line.unit_price = 0 and line.customer_id is null then 'stock_found'
        when line.unit_price = 0 then 'free_item'
        when line.is_credit_note then 'return'
        when line.quantity > 0 and line.unit_price > 0 then 'product_sale'
        else 'unknown'
    end as line_type,
    service.service_name,
    case
        when line.is_product and line.unit_price = 0 and line.quantity < 0
            then coalesce(reason.write_off_reason, 'No reason given')
    end as write_off_reason,
    coalesce(reason.is_confirmed_loss, false) as is_confirmed_loss
from line
left join undone on line.line_id = undone.line_id
left join service on line.line_id = service.line_id
left join reason on line.line_id = reason.line_id
