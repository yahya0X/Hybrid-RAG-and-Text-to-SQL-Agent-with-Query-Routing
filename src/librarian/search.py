import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import chromadb
from rank_bm25 import BM25Okapi

from src.config import load_config
from src.librarian.chunker import Chunk
from src.librarian.embed import embed_query

INDEX_DIR = Path("data/index")
RRF_K = 60   # standard constant for Reciprocal Rank Fusion


def tokenize(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


@dataclass
class Hit:
    chunk: Chunk
    score: float                   # fused rank score (for ordering only)
    similarity: float | None       # meaning similarity, 0 to 1 (None if not found by meaning)


class Librarian:
    def __init__(self) -> None:
        cfg = load_config()
        self.model = cfg["embeddings"]["model"]
        dense_weight = cfg["retrieval"]["meaning_vs_keywords"]
        self.weights = (dense_weight, 1 - dense_weight)
        self.final_k = cfg["retrieval"]["results_to_keep"]

        data = json.loads((INDEX_DIR / "chunks.json").read_text(encoding="utf-8"))
        self.chunks = {d["chunk_id"]: Chunk(**d) for d in data}
        self.order = list(self.chunks)
        self.bm25 = BM25Okapi([tokenize(self.chunks[i].search_text) for i in self.order])

        client = chromadb.PersistentClient(path=str(INDEX_DIR / "chroma"))
        self.collection = client.get_collection("docs")

    def _by_meaning(self, query: str, n: int) -> list[tuple[str, float]]:
        result = self.collection.query(query_embeddings=[embed_query(query, self.model)], n_results=n)
        return [(cid, 1 - dist) for cid, dist in zip(result["ids"][0], result["distances"][0])]

    def _by_words(self, query: str, n: int) -> list[tuple[str, float]]:
        scores = self.bm25.get_scores(tokenize(query))
        ranked = sorted(zip(self.order, scores), key=lambda pair: pair[1], reverse=True)[:n]
        return [(cid, float(s)) for cid, s in ranked if s > 0]

    def search(self, query: str, k: int | None = None, candidates: int = 20) -> list[Hit]:
        k = k or self.final_k
        by_meaning = self._by_meaning(query, candidates)
        by_words = self._by_words(query, candidates)
        similarity = dict(by_meaning)

        # Reciprocal Rank Fusion: each list gives points by position, then we add them up.
        scores: dict[str, float] = {}
        for weight, ranking in ((self.weights[0], by_meaning), (self.weights[1], by_words)):
            for rank, (cid, _) in enumerate(ranking, start=1):
                scores[cid] = scores.get(cid, 0.0) + weight / (RRF_K + rank)

        top = sorted(scores.items(), key=lambda pair: pair[1], reverse=True)[:k]
        return [Hit(self.chunks[cid], score, similarity.get(cid)) for cid, score in top]


if __name__ == "__main__":
    librarian = Librarian()
    for hit in librarian.search(" ".join(sys.argv[1:])):
        sim = f"{hit.similarity:.2f}" if hit.similarity is not None else "none"
        print(f"[{sim}] {hit.chunk.source} | {hit.chunk.section}")
