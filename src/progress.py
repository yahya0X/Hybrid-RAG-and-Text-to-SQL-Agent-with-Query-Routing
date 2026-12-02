"""Lets slow steps announce themselves, so the API can stream "routing...", "searching..." to the UI.

The pipeline calls report("stage") as it works. Nothing happens unless someone is listening,
so the command-line tools and the exam behave exactly as before.
"""
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar

STAGES = ("routing", "searching_documents", "querying_database", "writing_answer", "verifying")

_listener: ContextVar[Callable[[str], None] | None] = ContextVar("progress_listener", default=None)


def report(stage: str) -> None:
    listener = _listener.get()
    if listener is not None:
        listener(stage)


@contextmanager
def listening(callback: Callable[[str], None]) -> Iterator[None]:
    """Send every report() made inside this block (in this thread) to callback."""
    token = _listener.set(callback)
    try:
        yield
    finally:
        _listener.reset(token)
