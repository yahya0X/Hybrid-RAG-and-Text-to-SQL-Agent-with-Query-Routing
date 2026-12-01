import ollama


def embed_documents(texts: list[str], model: str) -> list[list[float]]:
    prefixed = [f"search_document: {t}" for t in texts]
    return ollama.embed(model=model, input=prefixed)["embeddings"]


def embed_query(text: str, model: str) -> list[float]:
    return ollama.embed(model=model, input=f"search_query: {text}")["embeddings"][0]
