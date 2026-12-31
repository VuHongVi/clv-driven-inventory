# Data quality

The source is one Excel workbook with two sheets and 1,067,371 rows. It is an export from a shop system, so it holds everything that touches an invoice. A quick filter (`quantity > 0 and price > 0`) gives £20.97M. Net product sales are £18.94M, 11% less.

![From the file to net product sales](../figures/sales_bridge.png)

## What was found and what was done

| # | Issue | How it was found | Size | Rule | Guarded by |
|---|---|---|---:|---|---|
| 1 | The second sheet repeats nine days of the first | Row counts per day jump in the overlap, and every repeated row exists line by line in the first sheet | 22,523 rows, £439K | Removed | `assert_repeated_export_is_identical` |
| 2 | Orders cancelled within a day | An as-of join finds the latest earlier sale of the same customer, product and quantity | 2,662 rows, £389K | Order and credit note both removed | `assert_undone_orders_cancel_out` |
| 3 | Stock counts booked as invoices with price zero | Zero price, no customer, notes from staff in the product name | 5,912 rows | Own fact table | `assert_every_line_is_accounted_for` |
| 4 | Write-offs without a reason | Empty note | 2,631 rows, £486K at selling price | Reported as they are | `not_null` on the reason |
| 5 | Postage, fees and corrections among the products | Codes such as `POST`, `D`, `BANK CHARGES` | 5,813 rows, £833K | Separated by a list of known codes | `assert_every_service_code_is_known` |
| 6 | Sales without a customer number | Empty field | 226,882 rows | Kept in sales and stock, left out of customer analysis | `relationships` to `dim_customer` |
| 7 | Identical lines on one invoice | Full duplicates that are not part of issue 1 | 11,812 rows | Kept: repeated scans | `assert_every_line_is_accounted_for` |
| 8 | One product, several names | Distinct names per code | 600 products | The name used most often | `unique` on `product_key` |
| 9 | Bulk orders that hide normal demand | More than 8 weeks of normal sales | 3,503 rows | Flagged, kept apart from regular demand | unit test `flags_bulk_orders_without_looking_ahead` |

## Known, and left in

**Some orders were credited and billed again.** Customer 15749 ordered for £22,998 on 11 January 2011. On 18 April the whole order was credited, and twelve minutes later it was billed again at lower prices, for £21,536. The credit note is in the returns, so net sales are right. But the sales before returns hold the order twice, and the customer model counts two orders where there was one.

264 lines of 95 customers follow this pattern, £41,000 in total: a credit note cancels an earlier sale in full, and the same customer gets the same quantity of the same product on a new invoice within three days. `python -m clv_inventory.robustness` finds them and computes the saving without them.

## Where every row goes

| Meaning | Rows |
|---|---:|
| Product sale | 1,013,757 |
| Return | 16,643 |
| Postage, fee or correction | 5,813 |
| Stock written off | 3,391 |
| Undone order | 2,662 |
| Stock found | 2,521 |
| Free item | 61 |
| Repeated export | 22,523 |
| **Total** | **1,067,371** |

`assert_every_line_is_accounted_for` checks that this adds up to the last row and the last pound, and `assert_no_line_is_lost_in_the_facts` that every line arrives in exactly one fact table.

## The tests

333 dbt tests run on GitHub on every change: 308 on columns, 13 on tables, 8 business rules and 4 unit tests. The unit tests feed small invented tables to the hardest models and compare the result with an answer worked out by hand:

- `matches_credit_notes_to_the_right_sale`
- `gives_every_line_one_meaning`
- `flags_bulk_orders_without_looking_ahead`
- `follows_a_customer_through_silence_and_return`

Every mart has an enforced contract. A renamed column or a changed type stops the build there and never reaches the report.

## For the people who own the source

1. **Make the reason for a write-off mandatory.** Two years of missing notes hide £486,000 of stock at selling price.
2. **Book stock counts outside the invoices.** A zero price is the only sign that a line is a count.
3. **Ask for a customer number at checkout.** 15% of the last year's sales cannot be linked to a customer.
