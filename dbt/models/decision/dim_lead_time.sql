select distinct
    cast(lead_time_weeks as integer) as lead_time_weeks,
    lead_time_weeks || case when lead_time_weeks = 1 then ' week' else ' weeks' end as lead_time_label
from {{ source('model_output', 'policy_replay') }}
