select
    lever.lever_key,
    lever.lever_name,
    lever.lever_group,
    cast(lever.lever_sort as integer) as lever_sort,
    lever.compared_with,
    lever.what_it_does,
    result.saving_gbp,
    result.saving_low_gbp,
    result.saving_high_gbp,
    result.saving_blind_gbp,
    result.saving_blind_low_gbp,
    result.saving_blind_high_gbp,
    result.yearly_cost_after_gbp,
    result.average_stock_after_gbp,
    result.lost_share_after
from {{ ref('seed_levers') }} as lever
left join {{ source('model_output', 'lever_saving') }} as result on lever.lever_key = result.lever_key
