with bounds as (

    -- From a Monday on, so that the first week of the weekly tables is complete too.
    select
        date_trunc('week', min(invoiced_at)) as start_date,
        last_day(cast(max(invoiced_at) as date)) as end_date
    from {{ ref('stg_retail__line') }}

),

days as (

    select cast(unnest(generate_series(start_date, end_date, interval 1 day)) as date) as date_day
    from bounds

)

select
    date_day,
    cast(date_trunc('week', date_day) as date) as week_start_date,
    cast(date_trunc('month', date_day) as date) as month_start_date,
    strftime(date_day, '%b %Y') as month_label,
    cast(year(date_day) as varchar) || ' Q' || cast(quarter(date_day) as varchar) as quarter_label,
    cast(year(date_day) as integer) as calendar_year,
    cast(month(date_day) as integer) as month_number,
    cast(isodow(date_day) as integer) as weekday_number,
    date_day > date '{{ var("last_complete_week") }}' + 6 as is_after_last_complete_week
from days
