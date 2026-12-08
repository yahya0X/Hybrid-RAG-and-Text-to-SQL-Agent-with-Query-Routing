"""The one place the pipeline calls the language model, so model-wide settings from config.yaml apply everywhere."""
import ollama

from src.config import load_config


def chat(**kwargs):
    """ollama.chat, with the model and the thinking setting from config.yaml filled in.

    A call can still pass its own model= (the reranker does). think=None means "not set": Ollama then uses the
    model's default, which is what qwen2.5 needs, since it has no thinking mode.
    """
    llm = load_config()["llm"]
    kwargs.setdefault("model", llm["model"])
    return ollama.chat(think=llm.get("think"), **kwargs)
