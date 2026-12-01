import ollama
from pydantic import BaseModel

from src.accountant.context import build_context
from src.config import load_config

SYSTEM = """You write SQLite queries that answer business questions.

Rules:
- Use only the tables and columns listed below. Never invent a column.
- Write one read-only SELECT statement. Never modify data.
- Follow the business term definitions exactly.
- Keep explanation to one short sentence.
- If the question is too vague for one query, leave sql empty and put a short clarifying question in clarification.
- If the database cannot answer the question, or the request is to change data, leave sql empty and explain in clarification.

{context}"""


class SQLAnswer(BaseModel):
    sql: str
    explanation: str
    tables: list[str]
    clarification: str


def generate_sql(question: str, feedback: str | None = None, notes: str | None = None,
                 hint: str | None = None) -> SQLAnswer:
    user = f"Question: {question}"
    if notes:
        user += f"\n\nCompany rules from the documents (apply them in the query):\n{notes}"
    if hint:
        user += f"\n\n{hint}"
    if feedback:
        user += f"\n\nYour previous attempt failed. Fix it.\n{feedback}"
    response = ollama.chat(
        model=load_config()["llm"]["model"],
        format=SQLAnswer.model_json_schema(),
        options={"temperature": 0, "num_predict": 600},   # cap the length: a stuck model must not run forever
        messages=[
            {"role": "system", "content": SYSTEM.format(context=build_context())},
            {"role": "user", "content": user},
        ],
    )
    return SQLAnswer.model_validate_json(response["message"]["content"])


