import sqlite3
from datetime import date
from pathlib import Path

import yaml

DB_PATH = Path("data/database/company.db")
DICTIONARY_PATH = Path("data/dictionary/dictionary.yaml")
EXAMPLES_PATH = Path("data/dictionary/examples.yaml")
MAX_SAMPLE_VALUES = 8   # list a column's values only if it has this few distinct ones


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
