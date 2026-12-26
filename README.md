# How much stock should an online wholesaler hold?

[![pipeline](https://github.com/VuHongVi/clv-driven-inventory/actions/workflows/ci.yml/badge.svg)](https://github.com/VuHongVi/clv-driven-inventory/actions/workflows/ci.yml)

A UK gift wholesaler sells 5,100 products to 5,900 customers. This project replays a year of its real orders under different ordering rules, prices every idea in pounds, and lists which customers to call first.

**SQL and dbt** on DuckDB · **Python** (NumPy, SciPy) · **Power BI** (PBIP, DAX) · **GitHub Actions**

![Decision page of the Power BI report](docs/images/decision.png)

## In 30 seconds

| | |
|---|---|
| **Question** | How much stock do about 2,000 products need, and should the best customers get their own stock? |
| **Answer** | Change the ordering rule twice: give bulk orders a delivery date, and follow last year's season. |
| **Worth** | £123,000 a year, 28% less than a simple ordering rule costs (95% interval £104,000 to £142,000). £297,000 of cash comes free, and lost sales fall from 7.5% to 5.9%. |
| **Surprise** | Customer value should not drive stock. Reserving stock for key customers loses £28,000 a year. |
| **Where customer value helps** | A call list of 72 key customers who went silent, with £134,000 of yearly sales at risk. |
| **Why believe it** | Every idea is judged on the same real orders. On 7 past dates, 46% of the customers on the list did not come back, against 11% of the other key customers. |

## Executive summary

**The problem.** A simple rule orders a multiple of recent sales, and that goes wrong in two ways. In April 2011 one customer bought 3,114 fairy cake flannels, 86 normal weeks of sales, and has not ordered since. The rule refills the shelf for that buyer. And in January it is still buying for Christmas: in mid-January 2011 it holds £1.4M more stock than the new rule.

**The approach.** The raw workbook mixes sales with postage, fees, stock counts and cancelled orders, so every line is classified first. Then 51 weeks of real orders are replayed, product by product, under each ordering rule. One judge prices them all: the cost of keeping stock plus the margin lost on empty shelves. Nine ideas went in, and three of them are worth acting on.

**The impact.** What each idea saves in a year:

| Idea | Saving a year | 95% interval | Verdict |
|---|---:|---:|---|
| Give bulk orders a delivery date | £85,800 | £71,800 to £101,500 | Do it |
| Follow last year's season | £37,200 | £25,500 to £49,200 | Do it |
| Cut lead time from 4 to 2 weeks | £70,300 | £60,200 to £81,600 | Negotiate |
| One 98% service level for all | £9,000 | £1,700 to £20,400 | Small |
| Service levels by ABC class (textbook) | £6,300 | −£1,100 to £17,600 | Not proven |
| Own safety factor per ABC class | £600 | −£4,100 to £4,000 | No |
| Own safety factor by customer value | −£5,600 | −£18,100 to £100 | No |
| Reserve stock for key customers | −£27,700 | not computed | No |
| Own safety factor per product | −£175,200 | −£216,200 to −£139,700 | No, it learns noise |

The first two are priced one on top of the other, the rest on top of both.

### Three recommendations

1. **Give bulk orders a delivery date.** An order above 8 weeks of normal sales is bought for that customer. It pays if at least 37% of the bulk sales accept the wait.
2. **Scale every order with last year's season.** For Monday 12 December 2011 the new rule fills 2,147 products up to £0.86M. The simple rule asks for £2.88M.
3. **Take the lead time to the suppliers.** Every week less is worth about £35,000 a year, so that is the most a faster delivery may cost.

And call the 72 silent key customers, half of them at random, so the calls prove what they bring. The [executive report](docs/executive_report.md) has the case on two pages.

## Architecture and data pipeline

```text
  UCI Online Retail II                          1,067,371 rows, two sheets, Dec 2009 to Dec 2011
          |
          v
+---------------------------------------------------------------------------------+
|  INGESTION   Python     download, check the SHA-256, load every cell as it is   |
+---------------------------------------------------------------------------------+
          |
          v
+---------------------------------------------------------------------------------+
|  STAGING       dbt      types, names, the repeated export flagged               |
|  INTERMEDIATE  dbt      what each line means, which sale a credit note belongs  |
|                         to, bulk orders found without looking ahead             |
|  MART          dbt      star schema with enforced contracts                     |
+---------------------------------------------------------------------------------+
          |                                                        ^
          v                                                        |  Parquet
+---------------------------------------------------------------------------------+
|  MODEL       Python     replay of the stock rules, one judge for all ideas,     |
|                         customer model with a seasonal clock, backtests         |
+---------------------------------------------------------------------------------+
          |
          v
+---------------------------------------------------------------------------------+
|  DECISION    dbt        savings, order list, call list: tested like the rest    |
+---------------------------------------------------------------------------------+
          |
          v
+---------------------------------------------------------------------------------+
|  POWER BI    PBIP       5 pages, a live cost simulator, a product drill-through |
+---------------------------------------------------------------------------------+
```

GitHub Actions runs all of it on every change, from the raw workbook to the decision tables, with 333 dbt tests and 44 Python tests. It then compares every number with the published ones in [`results/metrics.json`](results/metrics.json).

### The star schema

```mermaid
---
config:
  er:
    nodeSpacing: 24
    rankSpacing: 150
    minEntityHeight: 36
    entityPadding: 10
---
erDiagram
    direction LR
    dim_product  ||--o{ fct_order_line       : "1,013,757 sales lines"
    dim_customer ||--o{ fct_order_line       : ""
    dim_date     ||--o{ fct_order_line       : ""
    dim_country  ||--o{ fct_order_line       : ""
    dim_product  ||--o{ fct_return_line      : "16,643 returns"
    dim_customer ||--o{ fct_return_line      : ""
    dim_product  ||--o{ fct_stock_adjustment : "5,912 write-offs and finds"
    dim_product  ||--o{ fct_product_week     : "416,280 product weeks"
    dim_product  ||--o{ fct_stock_target     : "2,147 stock levels"
    dim_customer ||--o{ fct_customer_month   : "97,928 customer months"
    dim_customer ||--o{ fct_customer_state   : "5,851 scored customers"
```

Sales, returns and stock counts are three different events, so they are three fact tables. `fct_product_week` also has a row for weeks without a sale. Without them an average would only see the good weeks.

## Key analytical techniques

| Step | The usual way | What this project does, and why |
|---|---|---|
| **What is a sale?** | Drop negative quantities | Classifies every line and matches each credit note to its sale with an as-of join. The quick filter overstates sales by 11%. |
| **What is demand?** | Average of all orders | Separates bulk orders with two passes over the past 26 weeks, so an earlier bulk order cannot hide the next one and nothing looks into the future. |
| **How much safety stock?** | ABC classes with a service level each | Replays the real orders and compares pounds. ABC classes turn out to be worth £6,300, with an interval that includes zero. |
| **Is an idea better, or lucky?** | Compare two averages | 2,000 bootstrap samples of products. Factors per class or product are learned on one half-year and judged on the other. |
| **Who is about to leave?** | BG/NBD model as it is | Adds a seasonal clock. Without it the model expects 2% too few to 72% too many orders, depending on the month. With it the error is a steady 20% to 27%, and it ranks customers better on 7 of 7 dates. |
| **Who is valuable?** | Rank by predicted lifetime value | Tested against last year's sales. Both find 63% of future sales in their top 10%, so the simple number is used. |

The usual Python package for BG/NBD, `lifetimes`, is archived. The likelihoods are written out in [`purchase_model.py`](src/clv_inventory/purchase_model.py) with exact gradients, and a test checks that they find the estimates the authors published.

SQL choices such as the as-of join, windows instead of self-joins and sorted files are measured in [docs/performance.md](docs/performance.md).

## The dashboard

Each page answers one question, and its headline is a sentence with live numbers. Move a slider or set a filter, and the conclusion rewrites itself.

### Simulator: what if our costs are different?

![Simulator page](docs/images/simulator.png)

Margin, holding cost and lead time are assumptions, so the reader can change them. The new rule stays cheaper in all 25 combinations, by £89,000 to £148,000 a year. The measures look for the best safety factor again for every setting, so both rules always get their best chance:

```dax
Yearly Cost at Cover = [Keeping Stock at Cover] + [Lost Margin at Cover]

-- the lowest point of the cost curve, for the rule and the assumptions in context
Yearly Cost = MINX ( ALL ( Cover[Cover] ), [Yearly Cost at Cover] )

Best Cover =
VAR Costs = ADDCOLUMNS ( ALL ( Cover[Cover] ), "@cost", [Yearly Cost at Cover] )
RETURN
    MAXX ( TOPN ( 1, FILTER ( Costs, NOT ISBLANK ( [@cost] ) ), [@cost], ASC ), Cover[Cover] )
```

### Order list: what do we order on Monday?

![Order list page](docs/images/order_list.png)

After last Christmas weekly sales fell by 64%. The simple rule looks back at the peak and asks for 3.3 times as much stock. Class A holds 82% of the difference, so a buyer can start with a short list.

### Customers: whom should we call?

![Customers page](docs/images/customers.png)

A customer who orders every 10 days and has been silent for 39 is a bigger worry than one who orders twice a year. The small pictures compare both numbers in each row. They are SVG images written by a DAX measure:

```dax
Silence Picture =
VAR Scale = 96 / 365
VAR Gap = MIN ( [Usual Gap], 365 ) * Scale
VAR Silence = MIN ( [Silent Days], 365 ) * Scale
RETURN
    IF (
        [Silent Days] > 0,
        "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' "
            & "width='96' height='18' viewBox='0 0 96 18'>"
            & "<rect x='0' y='3' width='" & FORMAT ( MAX ( Gap, 1 ), "0.0" )
            & "' height='5' rx='1' fill='%23A9AEB8'/>"
            & "<rect x='0' y='10' width='" & FORMAT ( MAX ( Silence, 1 ), "0.0" )
            & "' height='5' rx='1' fill='%23E4570B'/></svg>"
    )
```

### Data quality: can the data be trusted?

![Data quality page](docs/images/data_quality.png)

The report shows its own test results from the last run on GitHub. It also hands a finding back to the warehouse: £486,000 of stock was written off without a reason.

A right-click on a product opens its own page with weekly demand, buyers and countries ([picture](docs/images/product.png)).

## What this project does not prove

- **Sales are not demand.** An order that was never placed because the shelf was empty is not in the file.
- **Margin (40%), holding cost (25% a year) and lead time (4 weeks) are assumptions.** The file has none of them. The simulator shows how the answer moves.
- **There is no stock on hand in the file**, so the order list gives the level to fill up to, and a buyer subtracts what is there.
- **One year was replayed**, and last year's season is one Christmas.
- **The call list finds customers who are likely to leave.** Whether a call brings them back needs the randomised test. It takes 322 names, about 11 months, to see a rise of 15 points.

## How to reproduce

Python 3.11 or newer. The download is 45 MB and comes from the UCI repository.

```bash
git clone https://github.com/VuHongVi/clv-driven-inventory.git
cd clv-driven-inventory
pip install -e ".[dev]"
export DBT_PROJECT_DIR=dbt DBT_PROFILES_DIR=dbt
# in PowerShell: $env:DBT_PROJECT_DIR = "dbt"; $env:DBT_PROFILES_DIR = "dbt"

python ingestion/download.py && python ingestion/load_raw.py
dbt build --exclude decision      # raw to star schema, with every test
python -m clv_inventory           # replay, customer model, results/metrics.json
dbt build --select decision       # model output to decision tables, with every test
```

**The report.** Open `powerbi/StockPlan.pbip` in Power BI Desktop and refresh. It reads the tables in `powerbi/data` from this repository over the web. Power BI asks once for access to `raw.githubusercontent.com`: choose *Anonymous* and keep the level it suggests. To use your own build, run `python -m clv_inventory.export` and set the parameter `DataFolder` to your local folder, with a backslash at the end.

## Repository

| Folder | What is in it |
|---|---|
| `ingestion/` | Download with hash check, load into DuckDB |
| `dbt/` | 27 models in four layers, seeds, 333 tests, exposures |
| `src/clv_inventory/` | Stock replay, judge, customer model, export, figures |
| `powerbi/` | Report and semantic model as text (PBIP), and the tables they read |
| `docs/` | [Executive report](docs/executive_report.md) · [Decision log](docs/decision_log.md) · [Data quality](docs/data_quality.md) · [Metric definitions](docs/metric_definitions.md) · [Performance](docs/performance.md) |
| `tests/`, `ci/`, `benchmarks/` | Python tests, checks on published numbers, measurements |

## Data

Chen, D. (2012), *Online Retail II*, UCI Machine Learning Repository, [doi.org/10.24432/C5CG6D](https://doi.org/10.24432/C5CG6D), licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The tables in `powerbi/data` are derived from it. Customers are numbers in the source, and no names are included.
