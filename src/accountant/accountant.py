import json
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from src.accountant.execute import run_query
from src.accountant.generate import generate_sql
from src.accountant.guardrails import check_sql
from src.config import load_config

LOG_PATH = Path("data/logs/blocked_queries.jsonl")


@dataclass
class AccountantResult:
    question: str
    status: str                 # "ok", "needs_clarification", "blocked" or "error"
    sql: str = ""
    explanation: str = ""
    message: str = ""           # clarifying question, block reason, or error text
    columns: list[str] = field(default_factory=list)
    rows: list[tuple] = field(default_factory=list)
    truncated: bool = False
    elapsed_ms: int = 0


def _log_blocked(question: str, sql: str, reason: str) -> None:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    entry = {"time": datetime.now().isoformat(timespec="seconds"),
             "question": question, "sql": sql, "reason": reason}
    with LOG_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


def ask(question: str, notes: str | None = None) -> AccountantResult:
    max_rows = load_config()["safety"]["max_rows"]
    feedback, error_text, sql, explanation = None, "", "", ""
    for _ in range(2):                                    # one retry if something goes wrong
        try:
            answer = generate_sql(question, feedback, notes)
        except Exception as error:                        # reply cut off or not valid JSON
            error_text = f"The model's reply was not usable ({type(error).__name__})."
            feedback = "Your last reply was cut off or invalid. Reply with the JSON only and keep explanation to one sentence."
            continue
        sql, explanation = answer.sql, answer.explanation

        if not sql.strip():
            return AccountantResult(question, "needs_clarification",
                                    message=answer.clarification or "I could not write a query for this.")

        guard = check_sql(sql)
        if not guard.ok:
            _log_blocked(question, sql, guard.reason)
            return AccountantResult(question, "blocked", sql, explanation, guard.reason)

        try:
            result = run_query(sql, max_rows)
        except Exception as error:                        # bad column name, timeout, ...
            error_text = str(error)
            feedback = f"Previous SQL:\n{sql}\nError: {error_text}"
            continue
        return AccountantResult(question, "ok", sql, explanation, "",
                                result.columns, result.rows, result.truncated, result.elapsed_ms)

    return AccountantResult(question, "error", sql, explanation, error_text)

def _show(result: AccountantResult) -> None:
    print(f"[{result.status}] {result.question}")
    if result.sql:
        print("\n" + result.sql.strip())
    if result.message:
        print("\n" + result.message)
    if result.status == "ok":
        print("\n" + " | ".join(result.columns))
        for row in result.rows[:20]:
            print(" | ".join(str(v) for v in row))
        more = " (showing 20)" if len(result.rows) > 20 else ""
        print(f"\n{len(result.rows)} rows in {result.elapsed_ms} ms{more}")


if __name__ == "__main__":
    _show(ask(" ".join(sys.argv[1:])))

