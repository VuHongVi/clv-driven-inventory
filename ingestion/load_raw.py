"""Load both sheets of the workbook into DuckDB exactly as delivered: every value becomes text.

Casting happens in the dbt staging layer, where it is tested. Sheet name and row number are kept, so
every number in a report can be traced back to one row of the workbook.

Run:  python ingestion/load_raw.py
"""

from __future__ import annotations

import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import duckdb
import openpyxl
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
DATABASE = Path(os.environ.get("RETAIL_DB", ROOT / "data" / "warehouse.duckdb"))
WORKBOOK = ROOT / "data" / "raw" / "online_retail_II.xlsx"
INTERIM = ROOT / "data" / "interim"
SHEETS = ["Year 2009-2010", "Year 2010-2011"]
HEADER = ["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country"]
COLUMNS = [
    "invoice",
    "stock_code",
    "description",
    "quantity",
    "invoice_date",
    "price",
    "customer_id",
    "country",
]


def read_sheet(sheet: str) -> Path:
    """Copy one sheet to Parquet as text."""
    workbook = openpyxl.load_workbook(WORKBOOK, read_only=True, data_only=True)
    rows = workbook[sheet].iter_rows(values_only=True)
    if list(next(rows)) != HEADER:
        raise ValueError(f"{sheet}: the header is not the expected one")
    values = [
        [None if value is None else str(value) for value in column] for column in zip(*rows, strict=True)
    ]
    size = len(values[0])
    table = pa.table(
        {"sheet_name": pa.array([sheet] * size), "row_number": pa.array(range(2, size + 2))}
        | {name: pa.array(column, pa.string()) for name, column in zip(COLUMNS, values, strict=True)}
    )
    path = INTERIM / f"{sheet.replace(' ', '_').lower()}.parquet"
    pq.write_table(table, path)
    return path


def main() -> None:
    INTERIM.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(max_workers=2) as pool:
        paths = [path.as_posix() for path in pool.map(read_sheet, SHEETS)]
    with duckdb.connect(str(DATABASE)) as connection:
        connection.execute("create schema if not exists raw")
        connection.execute(
            """
            create or replace table raw.online_retail_line as
            select *, current_timestamp as _loaded_at from read_parquet(?)
            """,
            [paths],
        )
        rows = connection.execute("select count(*) from raw.online_retail_line").fetchone()[0]
    print(f"raw.online_retail_line: {rows:,} rows")


if __name__ == "__main__":
    main()
