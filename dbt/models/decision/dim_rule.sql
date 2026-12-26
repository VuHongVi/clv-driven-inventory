select
    rule_key,
    rule_name,
    cast(rule_sort as integer) as rule_sort,
    what_it_does
from {{ ref('seed_rules') }}
