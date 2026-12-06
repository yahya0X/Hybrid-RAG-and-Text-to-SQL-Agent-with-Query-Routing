"""Does the written answer actually say what the query returned? No AI: plain text matching."""
import re
from dataclasses import dataclass, field
from datetime import date

MAX_ROWS_CHECKED = 10    # longer results cannot fit in a four-sentence answer, so they are not checked
MAX_TEXT_LENGTH = 60     # longer text values (descriptions) are paraphrased, not quoted

CITATION = re.compile(r"\[\d+\]")                       # "[1]" must not count as the number 1
NUMBER = re.compile(r"(?<![\w.])-?\d[\d,]*(?:\.\d+)?")  # 61, 215,124.50, -3.5
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
NUMBER_WORDS = {"zero": 0, "no": 0, "none": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
                "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}


@dataclass
class RowsCheck:
    checked: list[str] = field(default_factory=list)   # values that should appear in the answer
    missing: list[str] = field(default_factory=list)   # the ones that do not

    @property
    def coverage(self) -> float | None:
        if not self.checked:
            return None
        return 1 - len(self.missing) / len(self.checked)


def _numbers_in(text: str) -> list[tuple[float, int]]:
    """Every number in the answer, with how many decimals it was written with."""
    found = []
    for token in NUMBER.findall(text):
        token = token.replace(",", "")
        decimals = len(token.split(".")[1]) if "." in token else 0
        found.append((float(token), decimals))
    for word in re.findall(r"[a-z]+", text.lower()):
        if word in NUMBER_WORDS:
            found.append((float(NUMBER_WORDS[word]), 0))
    return found


def _number_said(value: float, numbers: list[tuple[float, int]]) -> bool:
    """206.0149 counts as said if the answer has 206.01 or 206; 215124.5 if it has 215,124.50."""
    return any(round(value, decimals) == written or round(value) == written for written, decimals in numbers)


def _text_said(value: str, answer: str) -> bool:
    text = answer.lower()
    if value.lower() in text or value.lower().replace("_", " ") in text:
        return True
    if ISO_DATE.match(value):   # 2026-08-03 may be written "August 3, 2026" or "3 August 2026"
        d = date.fromisoformat(value)
        month = d.strftime("%B").lower()
        return any(form in text for form in (f"{month} {d.day}, {d.year}", f"{d.day} {month} {d.year}",
                                             f"{month} {d.day}"))
    return False


def _values_to_check(rows: list[tuple]) -> list:
    if len(rows) == 1:
        return [v for v in rows[0] if v is not None]                 # one row: every value is the answer
    return [row[0] for row in rows if row and row[0] is not None]   # a list: its first column names each row


def check_rows(answer: str, rows: list[tuple], truncated: bool) -> RowsCheck:
    result = RowsCheck()
    if not rows or truncated or len(rows) > MAX_ROWS_CHECKED:
        return result                                          # nothing to compare, or too much
    clean = CITATION.sub(" ", answer)
    numbers = _numbers_in(clean)
    for value in _values_to_check(rows):
        if isinstance(value, bool):
            continue
        if isinstance(value, (int, float)):
            shown = str(value) if isinstance(value, int) else f"{value:.2f}"
            said = _number_said(float(value), numbers)
        else:
            value = str(value).strip()
            if not value or len(value) > MAX_TEXT_LENGTH:
                continue
            shown, said = value, _text_said(value, clean)
        result.checked.append(shown)
        if not said:
            result.missing.append(shown)
    return result
