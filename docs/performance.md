# Performance

Choices about queries and storage, measured on this data with DuckDB 2.0.1 on a laptop. Median of 5 runs, rows from DuckDB's own profiler. Run them again with `python benchmarks/run_benchmarks.py`. The results are in [`results/benchmarks.json`](../results/benchmarks.json).

| Question | Option | Time | Read |
|---|---|---:|---:|
| Normal sales of the 26 weeks before, for each product and week | **Window function** | **52 ms** | 421,000 rows |
| | Self-join | 174 ms | 842,000 rows |
| Which sale does a credit note belong to? | **As-of join** | 75 ms | 1,611,696 rows |
| | Join every earlier sale, rank, keep the first | 53 ms | 1,611,696 rows |
| One product, one quarter, out of 10.1 million lines | **File sorted by product and day** | **3 ms** | 1 row group |
| | Same file, unsorted | 48 ms | 83 row groups |

## What this means for the models

**Windows instead of self-joins.** [`int_sale_line__bulk`](../dbt/models/intermediate/int_sale_line__bulk.sql) needs the average of the 26 weeks before, twice. The window reads the table once per pass and is three times faster. It works because [`int_product_week__dense`](../dbt/models/intermediate/int_product_week__dense.sql) has a row for every week, so 26 rows are 26 weeks.

**The as-of join is chosen because it is clear, and it is slower here.** The question is "the latest sale before the credit note", and the as-of join says exactly that. Joining every pair and ranking them is a little faster on this data, because a customer rarely buys the same product often: only 44,140 pairs are built. With repeat purchases every day the number of pairs would explode and the as-of join would win.

**Sorting is the cheapest index.** Parquet keeps the smallest and largest value of every block of rows. When the file is sorted by the columns that people filter on, the engine skips 82 of 83 blocks. That is why [`fct_product_week`](../dbt/models/marts/fct_product_week.sql) is written in the order of product and week, which is how the report asks for it, and [`fct_order_line`](../dbt/models/marts/fct_order_line.sql) in the order of day and product.

## The same tables in a cloud warehouse

> These statements were **not run** for this project. They show how the choices above translate when the fact table has billions of rows.

BigQuery has no indexes. A partition limits the bytes that are read and billed, and clustering sorts the data within each partition:

```sql
create table marts.fct_order_line
partition by date_trunc(date_day, month)     -- every report filters on a period
cluster by product_key, customer_key         -- the two columns with the most selective filters
as select * from staging.order_line;
```

Snowflake cuts tables into micro-partitions by itself. A clustering key pays off for very large tables, in the range of terabytes, when queries scan far more than they return:

```sql
alter table marts.fct_order_line cluster by (date_trunc('month', date_day), product_key);
```

In dbt the same settings belong in the model, next to the logic they serve:

```sql
{{ config(
    materialized = 'incremental',
    partition_by = {'field': 'date_day', 'data_type': 'date', 'granularity': 'month'},
    cluster_by = ['product_key', 'customer_key']
) }}
```

What would change in the SQL: `asof join` exists in Snowflake with its own syntax, and in BigQuery the rank version is the one to use. `group by all` and `qualify` work in both.
