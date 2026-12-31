# How much stock should an online wholesaler hold?

[![pipeline](https://github.com/VuHongVi/clv-driven-inventory/actions/workflows/ci.yml/badge.svg)](https://github.com/VuHongVi/clv-driven-inventory/actions/workflows/ci.yml)

A UK gift wholesaler sells 5,100 products to 5,900 customers. This project replays a year of its real orders under different ordering rules, prices every idea in pounds, and lists which customers to call first.

**SQL and dbt** on DuckDB · **Python** (NumPy, SciPy) · **Power BI** (PBIP, DAX) · **GitHub Actions**

![Decision page of the Power BI report](docs/images/decision.png)

*The page shows the saving if every bulk customer accepts a delivery date. [What the saving depends on](#what-the-saving-depends-on) has the other cases.*

## In 30 seconds

| | |
|---|---|
| **Question** | How much stock do about 2,000 products need, and should the best customers get their own stock? |
| **Answer** | Change the ordering rule twice: give bulk orders a delivery date, and follow last year's season. |
| **Worth** | £123,000 a year if every bulk customer accepts a delivery date (95% interval £104,000 to £142,000). £55,000 if half of them do. With all of them, the new rule costs 28% less than a simple one and lost sales fall from 7.5% to 5.9%. Either way £297,000 of cash comes free. |
| **Assumptions** | 40% margin, 25% a year to hold stock, 4 weeks from order to delivery. None of them is in the data. |
| **First step** | Ten customers place 65% of bulk sales. It starts with ten phone calls, not with a new system. |
| **Surprise** | Customer value should not drive stock. Reserving stock for key customers loses £28,000 a year. |
| **Where customer value helps** | A call list of 72 key customers who went silent, with £121,000 of yearly sales at risk after credit notes (£134,000 before them, as the report page shows). |
| **Why believe it** | Every idea is judged on the same real orders. On 7 past dates, 46% of the customers on the list did not come back, against 11% of the other key customers. |

## Executive summary

**The problem.** A simple rule orders a multiple of recent sales, and that goes wrong in two ways. In May 2011 one customer bought 888 cat bowls, 92 normal weeks of sales, and did not buy that bowl again. The rule reads the order as a trend: a week later it raises the stock level from 84 bowls to 1,010. And in January it is still buying for Christmas: in mid-January 2011 it holds £1.4M more stock at selling price than the new rule.

**The approach.** The raw workbook mixes sales with postage, fees, stock counts and cancelled orders, so every line is classified first. Then 51 weeks of real orders are replayed, product by product, under each ordering rule. One judge prices them all: the cost of keeping stock plus the margin lost on empty shelves. Nine ideas went in, and three of them are worth acting on.

**The impact.** What each idea saves in a year:

| Idea | Saving a year | 95% interval | Verdict |
|---|---:|---:|---|
| Give bulk orders a delivery date | £85,800 | £71,800 to £101,500 | Do it if the buyers agree |
| Follow last year's season | £37,200 | £25,500 to £49,200 | Do it |
| Cut lead time from 4 to 2 weeks | £70,300 | £60,200 to £81,600 | Negotiate |
| One 98% service level for all | £9,000 | £1,700 to £20,400 | Small |
| Service levels by ABC class (textbook) | £6,300 | −£1,100 to £17,600 | Not proven |
| Own safety factor per ABC class | £600 | −£4,100 to £4,000 | No |
| Own safety factor by customer value | −£5,600 | −£18,100 to £100 | No |
| Reserve stock for key customers | −£27,700 | not computed | No |
| Own safety factor per product | −£175,200 | −£216,200 to −£139,700 | No, it learns noise |

The first two are priced one on top of the other, the rest on top of both. The first row counts on every bulk customer accepting the date.

### What the saving depends on

The file does not show whether bulk customers would wait, so this is the saving for each possible answer. An order that is refused counts as lost, with its whole margin.

| Bulk sales that accept a delivery date | Saving a year | 95% interval |
|---|---:|---:|
| 100% | £123,000 | £104,000 to £142,000 |
| 80% | £96,000 | £79,000 to £112,000 |
| 60% | £69,000 | £54,000 to £83,000 |
| 50% | £55,000 | £40,000 to £69,000 |
| 40% | £42,000 | £27,000 to £56,000 |
| Season rule only, nobody has to wait | £29,000 | £20,000 to £39,000 |

Every row uses a 40% margin, a holding cost of 25% a year and a lead time of 4 weeks. Taken on its own, the bulk rule stops paying at about 37% acceptance. The season rule is worth £29,000 alone and £37,200 on top of the bulk rule.

Ten customers place 65% of all bulk sales. That makes the first step practical: ten phone calls, before anything changes in a system. All ten are among the 19 largest customers, so ask them before the rule goes live.

One flaw stays in the data. 264 order lines were cancelled by a credit note and billed again within three days of it, so they count as demand twice. Without them the saving is £120,762 instead of £122,958.

### Three recommendations

1. **Give bulk orders a delivery date.** An order above 8 weeks of normal sales is bought for that customer. It pays if at least 37% of the bulk sales accept the wait, so call the ten largest buyers first.
2. **Scale every order with last year's season.** For Monday 12 December 2011 the new rule fills 2,147 products up to £0.86M. The simple rule asks for £2.88M.
3. **Take the lead time to the suppliers.** Every week less is worth about £35,000 a year, so that is the most a faster delivery may cost.

And call the 72 silent key customers, half of them at random, so the calls prove what they bring. The [executive report](docs/executive_report.md) has the case in full.

## Architecture and data pipeline

<p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/pipeline_dark.svg">
  <img src="docs/images/pipeline_light.svg" width="100%" alt="Data pipeline. Python checks and loads the raw workbook. dbt builds staging, intermediate and mart tables in DuckDB. A Python model reads the star schema, replays 51 weeks of stock rules under one judge, and scores the customers with a seasonal model that is backtested on 7 dates. Its results go back to dbt as Parquet, where the decision tables are tested. Power BI shows them on 5 pages. GitHub Actions runs everything up to the decision tables on every change.">
</picture>
</p>

The coloured loop is the part that matters. The model reads the star schema, and its results go back through dbt, so the order list and the call list are tested like every other table.

GitHub Actions runs all of it on every change, from the raw workbook to the decision tables, with 333 dbt tests and 44 Python tests. It then compares every number with the published ones in [`results/metrics.json`](results/metrics.json) and [`results/robustness.json`](results/robustness.json).

### The star schema

<p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/star_schema_dark.svg">
  <img src="docs/images/star_schema_light.svg" width="100%" alt="Star schema with 10 fact tables in rows and 6 dimensions in columns. A dot marks each of the 21 keys, and dbt tests every one. Five tables hold what happened: sales lines, returns, stock corrections, product weeks and customer months. Five tables hold what the model found: stock levels, scored customers, and three tables with the replays of the stock rules.">
</picture>
</p>

What the model found joins to the same dimensions as what happened, so one page of the report can show the sales of a product and its next order together.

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

Margin, holding cost and lead time are assumptions, so the reader can change them. If every bulk customer accepts, the new rule stays cheaper in all 25 combinations, by £89,000 to £148,000 a year. The measures look for the best safety factor again for every setting, so both rules always get their best chance:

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

After last Christmas the units sold in a week fell by 64%. The simple rule looks back at the peak and asks for 3.3 times as much stock. Class A holds 82% of the difference, so a buyer can start with a short list.

### Customers: whom should we call?

![Customers page](docs/images/customers.png)

A customer who orders every 10 days and has been silent for 39 is a bigger worry than one who orders twice a year. The small pictures compare both numbers in each row.

The page shows sales at risk before credit notes, £133,928. After the credit notes of the same year it is £120,927. Two customers make most of the difference. One of them, customer 15749, placed a single order that was credited in full and billed again at lower prices, so the page counts it twice.

The small pictures are SVG images written by a DAX measure:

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

- **Nobody knows yet whether bulk customers would wait.** The £123,000 needs all of them to accept a delivery date.
- **The saving is measured against a simple rule, not against today's practice**, which the file does not show.
- **Bulk orders are valued at the average selling price.** They were invoiced for 17% less. At invoiced prices the saving is £92,000 if every buyer accepts and £53,000 if half do.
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
dbt build --exclude decision         # raw to star schema, with every test
python -m clv_inventory              # replay, customer model, results/metrics.json
dbt build --select decision          # model output to decision tables, with every test
python -m clv_inventory.robustness   # the saving when an assumption fails, results/robustness.json
```

**The report.** Open `powerbi/StockPlan.pbip` in Power BI Desktop and refresh. It reads the tables in `powerbi/data` from this repository over the web. Power BI asks once for access to `raw.githubusercontent.com`: choose *Anonymous* and keep the level it suggests. To use your own build, run `python -m clv_inventory.export` and set the parameter `DataFolder` to your local folder, with a backslash at the end.

## Repository

| Folder | What is in it |
|---|---|
| `ingestion/` | Download with hash check, load into DuckDB |
| `dbt/` | 27 models in four layers, seeds, 333 tests, exposures |
| `src/clv_inventory/` | Stock replay, judge, customer model, robustness checks, export, figures |
| `powerbi/` | Report and semantic model as text (PBIP), and the tables they read |
| `docs/` | [Executive report](docs/executive_report.md) · [Decision log](docs/decision_log.md) · [Data quality](docs/data_quality.md) · [Metric definitions](docs/metric_definitions.md) · [Performance](docs/performance.md) |
| `tests/`, `ci/`, `benchmarks/` | Python tests, checks on published numbers, measurements |

## Use of AI

I used AI to write code, tests and text in this project. The questions, the metric definitions and the conclusions are my responsibility. [What the AI got wrong, and how it was caught](docs/ai_corrections.md). Every number can be rebuilt from the raw file.

## Data

Chen, D. (2012), *Online Retail II*, UCI Machine Learning Repository, [doi.org/10.24432/C5CG6D](https://doi.org/10.24432/C5CG6D), licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The tables in `powerbi/data` are derived from it. Customers are numbers in the source, and no names are included.

## Licence

Code: [MIT](LICENSE). Data: CC BY 4.0, as stated above.
