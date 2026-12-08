"""NMF topic modeling and upgrade-ready semantic embedding interface."""

from __future__ import annotations

import numpy as np
from sklearn.decomposition import NMF, TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import normalize

from app.nlp.preprocessor import TOKEN_RE, normalize_for_nlp


def _unicode_tokenizer(text: str) -> list[str]:
    return TOKEN_RE.findall(text)


class SemanticEmbedder:
    """Upgrade-ready semantic embedding interface.

    Uses SentenceTransformer when available and explicitly enabled; otherwise uses
    L2-normalized TF-IDF + TruncatedSVD latent semantic embeddings.
    """

    def __init__(self, use_transformer: bool = False, model_name: str = "paraphrase-multilingual-MiniLM-L12-v2"):
        self.model_name = model_name
        self._st_model = None
        self.backend_name = "tfidf-svd"
        if use_transformer:
            try:
                from sentence_transformers import SentenceTransformer  # type: ignore

                self._st_model = SentenceTransformer(model_name)
                self.backend_name = f"sentence-transformers:{model_name}"
            except Exception:
                self._st_model = None

    def encode(self, texts: list[str], languages: list[str] | None = None) -> np.ndarray:
        """Encode documents into L2-normalized semantic vectors."""
        if not texts:
            return np.zeros((0, 1))
        if self._st_model is not None:
            vecs = self._st_model.encode(texts, normalize_embeddings=True)
            return np.asarray(vecs, dtype=float)

        langs = languages or ["en"] * len(texts)
        norm_docs = [normalize_for_nlp(t, l) for t, l in zip(texts, langs)]
        vec = TfidfVectorizer(tokenizer=_unicode_tokenizer, token_pattern=None, ngram_range=(1, 2), max_features=3000)
        tfidf = vec.fit_transform(norm_docs)
        n_samples, n_features = tfidf.shape
        n_comp = min(64, max(1, min(n_samples - 1, n_features - 1)))
        if n_samples >= 3 and n_features >= 3 and n_comp >= 2:
            svd = TruncatedSVD(n_components=n_comp, random_state=42)
            dense = svd.fit_transform(tfidf)
        else:
            dense = tfidf.toarray()
        return normalize(dense, norm="l2")

    def similarity(self, texts: list[str], languages: list[str] | None = None) -> np.ndarray:
        """Compute pairwise semantic cosine similarity matrix."""
        if not texts:
            return np.zeros((0, 0))
        embeddings = self.encode(texts, languages=languages)
        return cosine_similarity(embeddings)


class NMFTopicModeler:
    """Modular topic modeler using TF-IDF and Non-negative Matrix Factorization."""

    def __init__(self, n_topics: int = 8, review_threshold: float = 0.22):
        self.n_topics = n_topics
        self.review_threshold = review_threshold

    def fit_transform(self, documents: list[str], languages: list[str] | None = None) -> dict:
        """Discover latent topics and assign top matching topics per document."""
        if not documents:
            return {"topics": [], "assignments": []}

        langs = languages or ["en"] * len(documents)
        norm_docs = [normalize_for_nlp(d, l) for d, l in zip(documents, langs)]
        valid_indices = [i for i, d in enumerate(norm_docs) if d.strip()]
        if len(valid_indices) < 2:
            return {"topics": [], "assignments": [[] for _ in documents]}

        vectorizer = TfidfVectorizer(
            tokenizer=_unicode_tokenizer,
            token_pattern=None,
            ngram_range=(1, 2),
            max_features=3500,
        )
        tfidf = vectorizer.fit_transform(norm_docs)
        feature_names = vectorizer.get_feature_names_out()

        k = min(self.n_topics, max(2, len(valid_indices) // 2), tfidf.shape[1])
        if k < 2:
            return {"topics": [], "assignments": [[] for _ in documents]}

        nmf = NMF(n_components=k, random_state=42, init="nndsvda", max_iter=300)
        doc_topic = nmf.fit_transform(tfidf)

        topics: list[dict] = []
        for idx, comp in enumerate(nmf.components_):
            top_indices = comp.argsort()[-6:][::-1]
            top_terms = [str(feature_names[i]) for i in top_indices if comp[i] > 0]
            if not top_terms:
                continue
            label = " / ".join(t.title() for t in top_terms[:3])
            slug = "-".join(t.lower().replace(" ", "-") for t in top_terms[:3])[:110]
            topics.append(
                {
                    "topic_index": idx,
                    "slug": slug or f"topic-{idx + 1}",
                    "name": label or f"Topic {idx + 1}",
                    "top_terms": top_terms,
                }
            )

        topic_by_idx = {t["topic_index"]: t for t in topics}
        assignments: list[list[dict]] = []
        for row_idx in range(len(documents)):
            weights = doc_topic[row_idx]
            total = float(weights.sum()) or 1.0
            norm_weights = weights / total
            ranked = sorted(enumerate(norm_weights), key=lambda x: x[1], reverse=True)
            doc_topics: list[dict] = []
            for t_idx, score in ranked[:2]:
                if t_idx not in topic_by_idx or score < 0.08:
                    continue
                doc_topics.append(
                    {
                        "slug": topic_by_idx[t_idx]["slug"],
                        "name": topic_by_idx[t_idx]["name"],
                        "top_terms": topic_by_idx[t_idx]["top_terms"],
                        "relevance_score": round(float(score), 4),
                        "needs_review": bool(score < self.review_threshold),
                    }
                )
            assignments.append(doc_topics)

        return {"topics": topics, "assignments": assignments}
