-- What each rule would order up to on Monday 12 December 2011, the first Monday after the data ends.
select
    product_key,
    average_price_gbp,
    weekly_units_recent,
    expected_units,
    cast(target_units as bigint) as target_units,
    cast(simple_target_units as bigint) as simple_target_units,
    cast(bulk_limit_units as bigint) as bulk_limit_units,
    target_units * average_price_gbp as target_gbp,
    simple_target_units * average_price_gbp as simple_target_gbp
from {{ source('model_output', 'stock_target') }}
