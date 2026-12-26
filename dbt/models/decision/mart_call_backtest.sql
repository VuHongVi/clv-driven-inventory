select
    cast(cutoff as date) as cutoff_date,
    cast(n_listed as integer) as n_listed,
    listed_gone_share,
    others_gone_share,
    listed_usual_sales as listed_usual_sales_gbp,
    listed_sales as listed_sales_gbp,
    auc_recency as auc_days_since_last_order,
    auc_plain as auc_standard_model,
    auc_seasonal as auc_seasonal_model,
    orders_ratio_plain as orders_ratio_standard_model,
    orders_ratio_seasonal as orders_ratio_seasonal_model,
    top_decile_model,
    top_decile_last_year,
    top_decile_perfect
from {{ source('model_output', 'call_backtest') }}
