# Decision log

Every choice that moves a number, what else was possible, and what the data said. The values live in [`config.py`](../src/clv_inventory/config.py) and [`dbt_project.yml`](../dbt/dbt_project.yml).

## The question

| Decision | Alternatives | Why |
|---|---|---|
| **Start from the decision, not from the model.** Every idea is priced in pounds a year on the same orders. | Report customer lifetime value and leave the rest to the reader | A CLV score alone changes nothing. Putting it to work in the stock rule showed that it should not be there (−£5,600 a year as a segment, −£27,700 as a reserve). The repository is named after the question, and the answer is no. |
| **The yardstick is a simple rule**: order up to a multiple of the average of the last 12 weeks, with the best possible multiple. | Compare with today's stock | The file has no stock levels. A yardstick at its own best setting makes the comparison fair, and harder to win. |

## Data

| Decision | Alternatives | Why |
|---|---|---|
| **Remove the nine days that the second sheet repeats** (1 to 9 December 2010, 22,523 rows) | Remove every duplicate row in the file | 11,812 identical lines on one invoice are repeated scans of the same product. Removing them would lose real sales. |
| **An order cancelled within 24 hours never happened.** Order and credit note both go. | Count the order as a sale and the credit note as a return | Two orders for 74,215 and 80,995 units were undone after 16 and 12 minutes. As sales they would be about four times as large as the largest real order line. |
| **A line is bulk above 8 weeks of normal sales** and at least 24 units. "Normal" is the average of the 26 weeks before, without earlier bulk orders. | One limit for all products, or the top 1% of lines | The limit is 1,690 units for the Regency cakestand and 7,381 for the rabbit night light today, so no single number fits both. Two passes are needed because one bulk order lifts the average that should detect the next. |
| **Orders that were credited and billed again stay in** (264 lines, £41,000) | Match every new invoice to the first one and drop it | The match works on product code, quantity and customer, so it misses a correction that changed one of them. The README gives the saving without these lines. |
| **Sales without a customer number stay** in sales and stock and leave the customer analysis | Drop them everywhere | They are 226,882 lines. Dropping them would understate demand. |
| **Weeks without a sale get a row** | Average over the weeks with sales | Demand would look higher than it is, most of all for slow products. |

## The stock model

| Decision | Alternatives | Why |
|---|---|---|
| **Replay real orders** week by week | Textbook formula with normally distributed demand | Demand here is lumpy and seasonal, which is where the formula fails. The replay makes no assumption about its shape. |
| **An order that finds an empty shelf is lost** | Assume the customer waits | An online shop shows no sign of waiting customers, and assuming it would make empty shelves look free. |
| **A bulk order that refuses the delivery date is lost, with its whole margin** | Assume that everyone waits, or serve those who refuse from the shelf | The headline is the case in which everyone waits. For every 10% of bulk sales that refuse, the saving falls by £13,500. |
| **Every unit is valued at the average selling price of its product** | The invoiced price of each order | One price per product keeps the replay simple, and it flatters the headline: bulk orders were invoiced for 17% less. At invoiced prices the saving is £92,000 if everyone accepts and £53,000 if half do. |
| **Cost = holding cost + margin on lost sales** | Fixed service level such as 98% | Two costs in pounds can be added up and argued about. A service level is an opinion. |
| **Every rule gets the one safety factor that was best over the whole year.** | Learn the factor on one half-year, judge on the other | Both are computed. The first gives £123,000, the second £168,000 [£140,000 to £224,000], because the simple rule suffers more from a factor that no longer fits. The headline is the lower number. |
| **Factors per class or product are learned on one half-year and judged on the other.** | Judge them on the data they were learned from | With one factor per product, 2,000 factors fit the past perfectly. Judged on the other half-year they cost £175,000 more. |
| **12 weeks of sales and the full season** | 12 settings tried: 4, 8, 12 or 26 weeks, and 0%, 50% or 100% of the season | £319,500 is the lowest cost of the twelve. The best setting without season costs £350,700. |
| **Only products with 26 weeks of history and sales in 10 of them** are steered by a rule | All products | About 2,000 products and 67.5% of sales. For the others a rule has too little to go on. |
| **Bootstrap over products, 2,000 draws** | No interval, or a bootstrap over weeks | Weeks in a stock simulation depend on each other, products much less. |

## The customer model

| Decision | Alternatives | Why |
|---|---|---|
| **A seasonal clock.** Time runs faster in weeks when the shop sells more. | Standard BG/NBD, or a rule on days since the last order | The standard model expects 72% too many orders in December and 2% too few in June. With the clock the error stays between 20% and 27%. It ranks customers better than the standard model on 7 of 7 dates and better than days of silence on 6 of 7. |
| **Key customers are the top 20% by sales of the last 52 weeks** | Top 20% by predicted lifetime value | Both capture 63% of future sales in their top 10%. The simple number can be explained in one sentence. |
| **Call below a 90% chance of being active** | 50%, the usual cut | At 90% the list has 60 to 96 names on each past date, enough to judge it, and its customers left at least 3 times as often as the others. |
| **Own implementation of BG/NBD and Gamma-Gamma** | The package `lifetimes` | It is archived and does not run on current NumPy. A test compares the estimates with the ones the authors published for the CDNOW sample. |
| **Half of the calls at random** | Call everybody and compare with last year | Customers who are called because they are silent would partly have come back anyway: on past dates 54% did. |

## Technology

| Decision | Alternatives | Why |
|---|---|---|
| **DuckDB and dbt** | A cloud warehouse | A million rows run in seconds on a laptop and on GitHub without an account. The SQL is close to BigQuery and Snowflake, see [performance.md](performance.md). |
| **Parquet files in the repository** for Power BI | A published dataset | Anyone can open the report without a login. The files are 7.5 MB. |
| **PBIP instead of PBIX** | One binary file | The model and the pages are text, so a change can be reviewed line by line. |
