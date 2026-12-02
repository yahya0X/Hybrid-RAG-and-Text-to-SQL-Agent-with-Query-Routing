import re
import sqlite3
from datetime import date
from pathlib import Path

import yaml

DB_PATH = Path("data/database/company.db")
DICTIONARY_PATH = Path("data/dictionary/dictionary.yaml")
EXAMPLES_PATH = Path("data/dictionary/examples.yaml")
MAX_SAMPLE_VALUES = 8   # list a column's values only if it has this few distinct ones
NO_SUCH_COLUMN = re.compile(r"no such column: (?:\w+\.)?(\w+)")


def column_hint(error: str) -> str:
    """Turn "no such column: country" into which table holds that column and how the tables join."""
    match = NO_SUCH_COLUMN.search(error)
    if not match:
        return ""
    column = match.group(1)
    con = sqlite3.connect(f"file:{DB_PATH.as_posix()}?mode=ro", uri=True)
    try:
        tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
        homes = [t for t in tables if any(c[1] == column for c in con.execute(f"PRAGMA table_info({t})"))]
        joins = [f"{t}.{fk[3]} = {fk[2]}.{fk[4]}" for t in tables for fk in con.execute(f"PRAGMA foreign_key_list({t})")]
    finally:
        con.close()
    if not homes:
        return f"Column {column} does not exist in any table. Use only the listed columns."
    return (f"Column {column} belongs to table {' and '.join(homes)}, which your query did not use correctly. "
            f"JOIN that table and write it as {homes[0]}.{column}. Join keys: {'; '.join(joins)}.")


def _schema_text(con: sqlite3.Connection, dictionary: dict) -> str:
    lines = []
    tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
    for table in tables:
        info = dictionary["tables"].get(table, {})
        lines.append(f"Table {table}: {info.get('description', '')}")
        links = {fk[3]: f"{fk[2]}.{fk[4]}" for fk in con.execute(f"PRAGMA foreign_key_list({table})")}
        for _, name, col_type, _, _, is_key in con.execute(f"PRAGMA table_info({table})"):
            notes = []
            if is_key:
                notes.append("primary key")
            if name in links:
                notes.append(f"links to {links[name]}")
            meaning = info.get("columns", {}).get(name)
            if meaning:
                notes.append(meaning)
            if col_type == "TEXT":
                values = [r[0] for r in con.execute(f"SELECT DISTINCT {name} FROM {table} LIMIT {MAX_SAMPLE_VALUES + 1}")]
                if len(values) <= MAX_SAMPLE_VALUES:
                    notes.append("values: " + ", ".join(str(v) for v in values))
            lines.append(f"  - {name} ({col_type})" + (": " + "; ".join(notes) if notes else ""))
        lines.append("")
    return "\n".join(lines)


def build_context() -> str:
    dictionary = yaml.safe_load(DICTIONARY_PATH.read_text(encoding="utf-8"))
    examples = yaml.safe_load(EXAMPLES_PATH.read_text(encoding="utf-8"))

    con = sqlite3.connect(f"file:{DB_PATH.as_posix()}?mode=ro", uri=True)
    try:
        schema = _schema_text(con, dictionary)
    finally:
        con.close()

    terms = "\n".join(f"- {term}: {meaning}" for term, meaning in dictionary["business_terms"].items())
    shots = "\n\n".join(f"Question: {e['question']}\nSQL:\n{e['sql'].strip()}" for e in examples)
    return (
        f"Today's date is {date.today().isoformat()}.\n\n"
        f"DATABASE ({dictionary['database']})\n\n{schema}\n"
        f"BUSINESS TERMS\n{terms}\n\n"
        f"EXAMPLES\n{shots}"
    )
