-- The two rule changes were priced one on top of the other, so they have to add up to the total.
with totals as (
    select
        sum(saving_gbp) filter (where lever_key in ('quote_bulk', 'follow_season')) as steps_gbp,
        sum(saving_gbp) filter (where lever_key = 'both_rule_changes') as total_gbp
    from {{ ref('mart_lever_saving') }}
)

select *
from totals
where steps_gbp is null or total_gbp is null or abs(steps_gbp - total_gbp) > 0.01
