# Metric definitions

One name, one definition, used the same way in dbt, Python and Power BI. Money is in pounds. The last 52 weeks end on 9 December 2011.

## Sales

| Metric | Definition | Where |
|---|---|---|
| **Gross sales** | Units × price of product lines. Without postage, fees, undone orders and the repeated export. | `fct_order_line.sales_gbp` |
| **Returned sales** | Value of credit notes that came later than 24 hours after the sale | `fct_return_line.returned_gbp` |
| **Net product sales** | Gross sales − returned sales | `Net Sales` |
| **Bulk order** | A line above 8 weeks of normal sales of the product and at least 24 units. Normal sales: average of the 26 weeks before, without earlier bulk orders. | `is_bulk_order` |
| **ABC class** | Products ranked by sales of the last 52 weeks. A: the first 80% of sales, B: the next 15%, C: the rest. | `dim_product.abc_class` |

## Stock

| Metric | Definition | Where |
|---|---|---|
| **Expected demand** | Average weekly units of the last 12 weeks × weeks until the next delivery can arrive (lead time + 1), scaled with last year's season under the new rule | `fct_stock_target.expected_units` |
| **Safety factor (cover)** | Stock level ÷ expected demand | `Cover` |
| **Stock level** | Order until stock on hand + stock on order reaches this number | `target_units` |
| **Holding cost** | Average stock at purchase price × 25% a year. Purchase price = selling price × (1 − margin). | `Keeping Stock` |
| **Margin lost** | Sales that found an empty shelf × 40% margin | `Lost Margin` |
| **Yearly cost** | Holding cost + margin lost, at the safety factor where the sum is lowest | `Yearly Cost` |
| **Sales lost to empty shelves** | Sales that found an empty shelf ÷ sales wanted from the shelf. The new rule does not serve bulk orders from the shelf, so it leaves them out of both. | `Lost Sales Share` |
| **Saving** | Yearly cost of the rule without the idea − yearly cost with it. Every bulk customer accepts a delivery date. | `mart_lever_saving` |
| **Acceptance** | Share of bulk sales whose buyers take a delivery date. An order that is refused is lost with its margin. | `results/robustness.json` |
| **95% interval** | The middle 95% of the saving over 2,000 bootstrap samples of products | `saving_low_gbp`, `saving_high_gbp` |
| **Cash freed** | Average stock at purchase price, simple rule − new rule | `Cash Freed` |

## Customers

| Metric | Definition | Where |
|---|---|---|
| **Known sales** | Sales with a customer number | `fct_customer_state` |
| **Active customer** | At least one order in the last 52 weeks | `Active Customers` |
| **Key customer** | Top 20% of active customers by sales of the last 52 weeks | `is_key_customer` |
| **Usual gap** | Average number of days between two order days, from the first order to the last | `usual_gap_days` |
| **Chance of being active** | BG/NBD model on a clock that runs with the season | `p_active` |
| **On the call list** | Key customer, at least two orders, chance below 90% | `is_on_call_list` |
| **Sales at risk** | (1 − chance of being active) × sales of the last 52 weeks, before credit notes. The Power BI page shows this one: £133,928. | `sales_at_risk_gbp` |
| **Sales at risk after credit notes** | The same with the credit notes of the last 52 weeks taken off the sales of each customer: £120,927. The documents quote this one. | `results/robustness.json` |
| **Did not come back** | No order in the 26 weeks after the list was made | `mart_call_backtest` |
| **Ordered again** | Share of a quarter's new customers with an order in month 1, 2, … after their first. Months that are not complete are left out. | `Ordered Again` |
