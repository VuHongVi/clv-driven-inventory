select distinct
    country as country_key,
    case
        when country = 'United Kingdom' then 'United Kingdom'
        when country in ('USA', 'Canada', 'Brazil', 'Australia', 'Japan', 'Singapore', 'Hong Kong', 'Korea',
            'Bahrain', 'Israel', 'Lebanon', 'Saudi Arabia', 'United Arab Emirates', 'Nigeria', 'RSA',
            'Thailand', 'Bermuda', 'West Indies') then 'Rest of the world'
        when country = 'Unspecified' then 'Unknown'
        else 'Rest of Europe'
    end as region
from {{ ref('int_line__classified') }}
