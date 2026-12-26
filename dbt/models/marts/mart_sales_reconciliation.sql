-- From the figure a quick filter on "quantity above zero" gives to net product sales, step by step.
with line as (

    select * from {{ ref('int_line__classified') }}

),

steps as (

    select 1 as step_sort, 'All lines with a positive amount' as step_name, false as is_deduction,
        (select sum(amount_gbp) from {{ ref('stg_retail__line') }} where amount_gbp > 0) as amount_gbp
    union all
    select 2, 'Nine days exported twice', true,
        (select -sum(amount_gbp) from {{ ref('stg_retail__line') }} where is_repeated_export and amount_gbp > 0)
    union all
    select 3, 'Postage, fees and corrections', true,
        (select -sum(amount_gbp) from line where line_type = 'service_or_fee' and amount_gbp > 0)
    union all
    select 4, 'Orders undone within a day', true,
        (select -sum(amount_gbp) from line where line_type = 'undone_order' and amount_gbp > 0)
    union all
    select 5, 'Later returns', true,
        (select sum(amount_gbp) from line where line_type = 'return')

)

select step_sort, step_name, amount_gbp from steps
union all
select 6, 'Net product sales', sum(amount_gbp) from steps
