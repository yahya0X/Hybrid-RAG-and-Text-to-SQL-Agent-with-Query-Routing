import json

from src.llm import chat


SYSTEM = (
    "You check search results. A passage is useful if a person could answer the question "
    "from it, even if the question is worded differently from the passage. "
    "The section title is part of the passage and counts as evidence. "
    "Score 0 to 10: 9-10 = the passage gives the answer; 6-8 = it gives part of the answer; "
    "3-5 = same subject but no answer; 0-2 = unrelated. Reply with JSON."
)
SCHEMA = {
    "type": "object",
    "properties": {"score": {"type": "integer"}},
    "required": ["score"],
}


def judge(query: str, section: str, text: str, model: str) -> int:
    """Ask the local model how well one passage answers the question (0 to 10)."""
    response = chat(
        model=model,
        format=SCHEMA,
        options={"temperature": 0},   # same input, same score
        messages=[
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"Question: {query}\n\nSection title: {section}\nSection text: {text}"},
        ],
    )
    try:
        score = int(json.loads(response["message"]["content"])["score"])
    except (KeyError, ValueError, TypeError):
        return 0   # an unreadable reply counts as "does not answer"
    return max(0, min(10, score))
