"""Measure the query and storage choices described in docs/performance.md.

Run:  python benchmarks/run_benchmarks.py

Each query runs several times and the median counts. Alternatives must return the same answer.
"""

from __future__ import annotations

import json
import shutil
import statistics
import time
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "data" / "warehouse.duckdb"
SCRATCH = ROOT / "data" / "benchmark"
RESULT = ROOT / "results" / "benchmarks.json"
COPIES = 10  # 1 million rows x 10


def measure(connection: duckdb.DuckDBPyConnection, query: str, repeats: int = 5) -> dict:
    times = []
    for _ in range(repeats):
        started = time.perf_counter()
        connection.execute(query).fetchall()
        times.append(time.perf_counter() - started)
    explained = connection.execute(f"explain (analyze, format json) {query}").fetchall()[0][1]
    profile = json.loads(explained)["query"]
    return {
        "milliseconds": round(1000 * statistics.median(times), 1),
        "rows_scanned": profile["total_rows_scanned"],
        "row_groups_scanned": profile["total_row_groups_scanned"],
    }


def latest_earlier_sale(connection) -> dict:
    """Which sale does a credit note belong to? As-of join, or join all pairs and rank them."""
    connection.execute("""
        create temp table line as
        select line_id, customer_id, product_code, quantity, invoiced_at, is_credit_note
        from staging.stg_retail__line
        where not is_repeated_export and is_product and customer_id is not null and unit_price > 0
    """)
    credit = "(select * from line where is_credit_note)"
    sale = "(select * from line where not is_credit_note)"
    keys = "credit.customer_id = sale.customer_id and credit.product_code = sale.product_code"
    as_of = f"""
        select count(*), max(credit.invoiced_at - sale.invoiced_at)
        from {credit} as credit asof join {sale} as sale
            on {keys} and credit.invoiced_at >= sale.invoiced_at"""
    ranked = f"""
        select count(*), max(waited) from (
            select credit.invoiced_at - sale.invoiced_at as waited
            from {credit} as credit join {sale} as sale
                on {keys} and credit.invoiced_at >= sale.invoiced_at
            qualify row_number() over (partition by credit.line_id order by sale.invoiced_at desc) = 1
        )"""
    assert connection.execute(as_of).fetchone() == connection.execute(ranked).fetchone()
    pairs = connection.execute(f"""
        select count(*) from {credit} as credit join {sale} as sale
            on {keys} and credit.invoiced_at >= sale.invoiced_at""").fetchone()[0]
    return {
        "as_of_join": measure(connection, as_of),
        "join_and_rank": measure(connection, ranked),
        "pairs_built_by_join": pairs,
    }


def normal_sales(connection) -> dict:
    """Average of the 26 weeks before, for every product and week: window function or self-join."""
    grid = "intermediate.int_product_week__dense"
    window = f"""
        select count(*), round(sum(normal), 3) from (
            select avg(units) over (
                partition by product_code order by week_start_date rows between 26 preceding and 1 preceding
            ) as normal
            from {grid}
        )"""
    join = f"""
        select count(*), round(sum(normal), 3) from (
            select now.product_code, now.week_number, avg(before.units) as normal
            from {grid} as now
            left join {grid} as before
                on now.product_code = before.product_code
                and before.week_number between now.week_number - 26 and now.week_number - 1
            group by 1, 2
        )"""
    assert connection.execute(window).fetchone() == connection.execute(join).fetchone()
    return {"window_function": measure(connection, window), "self_join": measure(connection, join)}


def file_layout(connection) -> dict:
    """One product, one quarter, from 10 million order lines stored in two ways."""
    shutil.rmtree(SCRATCH, ignore_errors=True)
    SCRATCH.mkdir(parents=True)
    path = SCRATCH.as_posix()
    connection.execute(f"""
        create temp table big as
        select product_key || '-' || copy as product_key, date_day, customer_key, units, sales_gbp
        from marts.fct_order_line cross join range({COPIES}) as copies(copy)""")
    connection.execute(
        f"copy (select * from big order by hash(product_key, date_day, units)) to '{path}/any.parquet'"
    )
    connection.execute(f"copy (select * from big order by product_key, date_day) to '{path}/sorted.parquet'")
    question = """
        select sum(units), count(*) from read_parquet('{path}/{name}.parquet')
        where product_key = '85123A-3' and date_day between date '2011-07-01' and date '2011-09-30'"""
    unsorted, by_product = (question.format(path=path, name=name) for name in ("any", "sorted"))
    assert connection.execute(unsorted).fetchone() == connection.execute(by_product).fetchone()
    result = {
        "n_rows": connection.execute("select count(*) from big").fetchone()[0],
        "unsorted_file": measure(connection, unsorted),
        "sorted_by_product_and_day": measure(connection, by_product),
    }
    shutil.rmtree(SCRATCH)
    return result


def main() -> None:
    with duckdb.connect() as connection:
        connection.execute(f"attach '{DATABASE.as_posix()}' as warehouse (read_only)")
        connection.execute("use warehouse")
        results = {
            "duckdb_version": duckdb.__version__,
            "latest_earlier_sale": latest_earlier_sale(connection),
            "normal_sales": normal_sales(connection),
            "file_layout": file_layout(connection),
        }
    RESULT.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
