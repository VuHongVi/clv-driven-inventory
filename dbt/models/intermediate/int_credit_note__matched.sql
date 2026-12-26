{#- Which sale does each credit note belong to?

    An as-of join states the question directly: the latest sale before the credit note. It is chosen for
    clarity, not for speed. A customer rarely buys the same product often, so joining every credit note
    to every earlier sale and ranking them is just as fast on this data (docs/performance.md). -#}
with line as (

    select * from {{ ref('stg_retail__line') }}
    where not is_repeated_export
        and is_product
        and customer_id is not null

),

credit as (

    select * from line
    where is_credit_note and quantity < 0

),

sale as (

    -- Two identical lines on one invoice would tie in the joins below. The first one wins, so that
    -- every computer picks the same line.
    select
        customer_id,
        product_code,
        quantity,
        invoiced_at,
        min(line_id) as line_id
    from line
    where not is_credit_note and quantity > 0 and unit_price > 0
    group by all

),

sale_moment as (

    select
        customer_id,
        product_code,
        invoiced_at,
        min(line_id) as line_id
    from sale
    group by all

),

same_quantity as (

    select
        credit.line_id as credit_line_id,
        sale.line_id as sale_line_id,
        sale.invoiced_at as sold_at
    from credit
    asof inner join sale
        on credit.customer_id = sale.customer_id
        and credit.product_code = sale.product_code
        and -credit.quantity = sale.quantity
        and credit.invoiced_at >= sale.invoiced_at

),

any_quantity as (

    select
        credit.line_id as credit_line_id,
        sale_moment.line_id as sale_line_id,
        sale_moment.invoiced_at as sold_at
    from credit
    asof inner join sale_moment
        on credit.customer_id = sale_moment.customer_id
        and credit.product_code = sale_moment.product_code
        and credit.invoiced_at >= sale_moment.invoiced_at

),

combined as (

    select
        credit.line_id as credit_line_id,
        coalesce(same_quantity.sale_line_id, any_quantity.sale_line_id) as sale_line_id,
        coalesce(same_quantity.sold_at, any_quantity.sold_at) as sold_at,
        credit.invoiced_at as credited_at,
        same_quantity.sale_line_id is not null as is_same_quantity,
        -- One sale can be undone only once.
        row_number() over (
            partition by same_quantity.sale_line_id order by credit.invoiced_at, credit.line_id
        ) = 1 as is_first_credit
    from credit
    left join same_quantity on credit.line_id = same_quantity.credit_line_id
    left join any_quantity on credit.line_id = any_quantity.credit_line_id

)

select
    credit_line_id,
    sale_line_id,
    cast(date_diff('day', sold_at, credited_at) as integer) as days_after_sale,
    case
        when sale_line_id is null then 'no_sale_found'
        when is_same_quantity and is_first_credit
            and credited_at <= sold_at + interval {{ var('undo_hours') }} hour then 'undone'
        when is_same_quantity then 'returned_in_full'
        else 'returned_in_part'
    end as match_kind
from combined
