"""
Hybrid Semantic + Lexical Vector RAG Engine for Virabha AI.
- Stores timestamped chunks from all 10 curated swing-trading YouTube videos + core playbook.
- Uses Gemini Embeddings (cosine similarity) when available, blended with scikit-learn TF-IDF
  so retrieval works deterministically at 100% uptime even offline.
"""

import gc
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
from google import genai
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.config import get_settings
from app.playbook import STRATEGY_PLAYBOOK

logger = logging.getLogger(__name__)

VECTOR_STORE_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "virabha_vector_store.json"


def _embed_text_gemini(text: str) -> Optional[List[float]]:
    settings = get_settings()
    if not settings.gemini_api_key.strip():
        return None
    try:
        client = genai.Client(api_key=settings.gemini_api_key)
        res = client.models.embed_content(model="gemini-embedding-001", contents=text[:2000])
        if res.embeddings and len(res.embeddings) > 0:
            return list(res.embeddings[0].values)
    except Exception as exc:
        logger.debug("Gemini embedding skipped (using TF-IDF): %s", exc)
    return None


class VirabhaRAGEngine:
    def __init__(self) -> None:
        self.documents: List[Dict[str, Any]] = []
        self._vectorizer: Optional[TfidfVectorizer] = None
        self._tfidf_matrix: Any = None
        self._dense_matrix: Optional[np.ndarray] = None
        self._loaded: bool = False

    def load(self, force_reload: bool = False) -> None:
        if self._loaded and not force_reload:
            return

        docs: List[Dict[str, Any]] = []
        # Always seed with the distilled deterministic playbook
        for item in STRATEGY_PLAYBOOK:
            docs.append(
                {
                    "id": item["id"],
                    "title": item["title"],
                    "source": item["source"],
                    "timestamp": "Playbook Rule",
                    "url": "",
                    "text": f"{item['title']}. {item['rules']}",
                    "embedding": None,
                }
            )

        # Load ingested YouTube transcript chunks if present
        if VECTOR_STORE_PATH.exists():
            try:
                stored = json.loads(VECTOR_STORE_PATH.read_text(encoding="utf-8"))
                if isinstance(stored, list):
                    docs.extend(stored)
                del stored
            except Exception as exc:
                logger.warning("Could not read vector store %s: %s", VECTOR_STORE_PATH, exc)

        self.documents = docs
        corpus = [d["text"] for d in docs]
        self._vectorizer = TfidfVectorizer(stop_words="english", max_features=4000, ngram_range=(1, 2))
        self._tfidf_matrix = self._vectorizer.fit_transform(corpus)
        del corpus

        # Build compact normalized float32 embedding matrix and drop duplicate Python list[float] vectors
        emb_dims = {len(d["embedding"]) for d in docs if d.get("embedding") is not None}
        if len(emb_dims) == 1:
            dim = next(iter(emb_dims))
            mat = np.zeros((len(docs), dim), dtype=np.float32)
            for idx, d in enumerate(docs):
                raw_emb = d.pop("embedding", None)
                if raw_emb is not None and len(raw_emb) == dim:
                    vec = np.asarray(raw_emb, dtype=np.float32)
                    norm = np.linalg.norm(vec)
                    if norm > 0:
                        mat[idx] = vec / norm
            self._dense_matrix = mat
        else:
            for d in docs:
                d.pop("embedding", None)
            self._dense_matrix = None

        self._loaded = True
        gc.collect()
        logger.info("Virabha RAG loaded %d knowledge chunks (dense float32=%s).", len(self.documents), self._dense_matrix is not None)

    def retrieve(self, query: str, top_k: int = 4) -> List[Dict[str, Any]]:
        self.load()
        if not self.documents or self._vectorizer is None:
            return []

        q_vec = self._vectorizer.transform([query])
        lexical_scores = cosine_similarity(q_vec, self._tfidf_matrix).flatten()

        final_scores = lexical_scores.copy()
        if self._dense_matrix is not None:
            q_emb = _embed_text_gemini(query)
            if q_emb is not None and len(q_emb) == self._dense_matrix.shape[1]:
                q_arr = np.asarray(q_emb, dtype=np.float32)
                norm = np.linalg.norm(q_arr)
                if norm > 0:
                    semantic_scores = self._dense_matrix @ (q_arr / norm)
                    final_scores = 0.65 * semantic_scores + 0.35 * lexical_scores

        top_indices = np.argsort(final_scores)[::-1][:top_k]
        results: List[Dict[str, Any]] = []
        for idx in top_indices:
            doc = self.documents[int(idx)]
            results.append(
                {
                    "id": doc["id"],
                    "title": doc["title"],
                    "source": doc["source"],
                    "timestamp": doc.get("timestamp", ""),
                    "url": doc.get("url", ""),
                    "score": round(float(final_scores[int(idx)]), 4),
                    "text": doc["text"],
                }
            )
        return results

    def status(self) -> Dict[str, Any]:
        self.load()
        video_chunks = [d for d in self.documents if d.get("url")]
        return {
            "total_chunks": len(self.documents),
            "playbook_chunks": len(self.documents) - len(video_chunks),
            "youtube_transcript_chunks": len(video_chunks),
            "dense_embeddings_active": self._dense_matrix is not None,
            "store_path": str(VECTOR_STORE_PATH),
        }


rag_engine = VirabhaRAGEngine()