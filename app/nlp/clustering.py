"""Topic clustering using TF-IDF, cosine similarity, and agglomerative/DBSCAN clustering."""

from __future__ import annotations

import numpy as np
from sklearn.cluster import DBSCAN, AgglomerativeClustering
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import silhouette_score
from sklearn.metrics.pairwise import cosine_similarity

from app.nlp.preprocessor import TOKEN_RE, normalize_for_nlp


def _unicode_tokenizer(text: str) -> list[str]:
    return TOKEN_RE.findall(text)


def cluster_articles_tfidf(
    texts: list[str],
    languages: list[str] | None = None,
    distance_threshold: float = 0.88,
    algorithm: str = "agglomerative",
) -> dict:
    """Cluster texts without forcing unrelated articles together.

    Returns cluster labels (0..k-1 or -1 for singleton/noise), silhouette score,
    and pairwise cosine similarity matrix.
    """
    n = len(texts)
    if n == 0:
        return {"labels": [], "silhouette": None, "similarity_matrix": []}
    if n == 1:
        return {"labels": [0], "silhouette": None, "similarity_matrix": [[1.0]]}

    langs = languages or ["en"] * n
    norm_docs = [normalize_for_nlp(t, lang) for t, lang in zip(texts, langs)]
    if not any(d.strip() for d in norm_docs):
        return {"labels": list(range(n)), "silhouette": None, "similarity_matrix": np.eye(n).tolist()}

    vectorizer = TfidfVectorizer(
        tokenizer=_unicode_tokenizer,
        token_pattern=None,
        ngram_range=(1, 1),
        sublinear_tf=True,
        max_features=4000,
    )
    tfidf = vectorizer.fit_transform(norm_docs)
    sim_matrix = cosine_similarity(tfidf)
    dist_matrix = np.clip(1.0 - sim_matrix, 0.0, 2.0)

    if algorithm == "dbscan":
        model = DBSCAN(eps=distance_threshold, min_samples=2, metric="precomputed")
        labels = model.fit_predict(dist_matrix).tolist()
    else:
        model = AgglomerativeClustering(
            n_clusters=None,
            metric="precomputed",
            linkage="average",
            distance_threshold=distance_threshold,
        )
        labels = model.fit_predict(dist_matrix).tolist()

    unique_non_noise = {lbl for lbl in labels if lbl != -1}
    sil: float | None = None
    if 1 < len(unique_non_noise) < n:
        try:
            sil = round(float(silhouette_score(dist_matrix, labels, metric="precomputed")), 4)
        except Exception:
            sil = None

    return {
        "labels": labels,
        "silhouette": sil,
        "similarity_matrix": sim_matrix.round(4).tolist(),
    }
