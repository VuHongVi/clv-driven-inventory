-- Rows and pounds must add up from the raw workbook to the classified lines. No type may be 'unknown'.
with raw_total as (

    select count(*) as n_rows, sum(cast(quantity as double) * cast(price as double)) as amount_gbp
    from {{ source('raw', 'online_retail_line') }}

),

classified as (

    select count(*) as n_rows, sum(amount_gbp) as amount_gbp,
        count(*) filter (where line_type = 'unknown') as n_unknown
    from {{ ref('int_line__classified') }}

),

removed as (

    select count(*) as n_rows, sum(amount_gbp) as amount_gbp
    from {{ ref('stg_retail__line') }}
    where is_repeated_export

)

select *
from raw_total, classified, removed
where raw_total.n_rows <> classified.n_rows + removed.n_rows
    or abs(raw_total.amount_gbp - classified.amount_gbp - removed.amount_gbp) > 0.01
    or classified.n_unknown > 0
