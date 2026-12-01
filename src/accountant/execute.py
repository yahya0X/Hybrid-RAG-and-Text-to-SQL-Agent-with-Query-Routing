import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

DB_PATH = Path("data/database/company.db")


@dataclass
class QueryResult:
    columns: list[str]
    rows: list[tuple]
    truncated: bool       # True if more rows existed than max_rows
    elapsed_ms: int


def run_query(sql: str, max_rows: int = 1000, timeout_s: float = 5.0) -> QueryResult:
    # Lock 1: the database file is opened read-only.
    con = sqlite3.connect(f"file:{DB_PATH.as_posix()}?mode=ro", uri=True)
    # Lock 2: the connection itself refuses to write.
    con.execute("PRAGMA query_only = ON")
    # Lock 3: a query that runs longer than timeout_s is stopped.
    start = time.monotonic()
    con.set_progress_handler(lambda: time.monotonic() - start > timeout_s, 100_000)
    try:
        cursor = con.execute(sql)
        columns = [d[0] for d in cursor.description]
        rows = cursor.fetchmany(max_rows + 1)   # Lock 4: never read more than the row limit
    finally:
        con.close()
    return QueryResult(columns, rows[:max_rows], len(rows) > max_rows, int((time.monotonic() - start) * 1000))
