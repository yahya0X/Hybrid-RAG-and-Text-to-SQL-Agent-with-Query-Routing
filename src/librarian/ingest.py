import json
from dataclasses import asdict
from pathlib import Path

import chromadb

from src.config import load_config
from src.librarian.chunker import load_chunks
from src.librarian.embed import embed_documents

INDEX_DIR = Path("data/index")


def main() -> None:
    cfg = load_config()
    chunks = load_chunks(Path(cfg["docs_folder"]))
    INDEX_DIR.mkdir(parents=True, exist_ok=True)

    # Index 1: keep every passage in a plain file (the word index is built from it).
    (INDEX_DIR / "chunks.json").write_text(
        json.dumps([asdict(c) for c in chunks], indent=2), encoding="utf-8"
    )

    # Index 2: the meaning index in ChromaDB.
    client = chromadb.PersistentClient(path=str(INDEX_DIR / "chroma"))
    try:
        client.delete_collection("docs")     # rebuild from scratch each time
    except Exception:
        pass
    collection = client.create_collection("docs", metadata={"hnsw:space": "cosine"})

    vectors = embed_documents([c.search_text for c in chunks], cfg["embeddings"]["model"])
    collection.add(
        ids=[c.chunk_id for c in chunks],
        embeddings=vectors,
        documents=[c.text for c in chunks],
        metadatas=[{"source": c.source, "section": c.section} for c in chunks],
    )
    print(f"Indexed {len(chunks)} passages from {len({c.source for c in chunks})} documents")


if __name__ == "__main__":
    main()
