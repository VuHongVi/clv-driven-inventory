"""Print row count and content hash of a table. Row order does not matter.

Run:  python ci/table_fingerprint.py marts.fct_order_line
"""

import os
import sys

import duckdb

with duckdb.connect(os.environ.get("RETAIL_DB", "data/warehouse.duckdb"), read_only=True) as connection:
    for table in sys.argv[1:]:
        query = f"select count(*), sum(cast(hash(t) as hugeint)) from {table} as t"
        print(table, *connection.execute(query).fetchone())
