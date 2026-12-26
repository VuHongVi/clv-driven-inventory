-- The last step of the bridge must equal order lines minus returns.
select *
from (
    select
        (select amount_gbp from {{ ref('mart_sales_reconciliation') }} where step_sort = 6) as bridge_gbp,
        (select sum(sales_gbp) from {{ ref('fct_order_line') }})
        - (select sum(returned_gbp) from {{ ref('fct_return_line') }}) as facts_gbp
) as compared
where abs(bridge_gbp - facts_gbp) > 0.01
