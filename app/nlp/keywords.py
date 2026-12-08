"""TF-IDF keyword and keyphrase extraction."""

from __future__ import annotations

from collections import Counter

from sklearn.feature_extraction.text import TfidfVectorizer

from app.nlp.preprocessor import TOKEN_RE, normalize_for_nlp, tokenize


def _unicode_tokenizer(text: str) -> list[str]:
    return TOKEN_RE.findall(text)


def extract_keywords_for_corpus(
    documents: list[str],
    languages: list[str] | None = None,
    top_k: int = 8,
) -> list[list[dict]]:
    """Compute TF-IDF ranked keywords and frequencies for a list of documents."""
    if not documents:
        return []

    langs = languages or ["en"] * len(documents)
    normalized_docs = [normalize_for_nlp(doc, lang) for doc, lang in zip(documents, langs)]
    non_empty = [d for d in normalized_docs if d.strip()]
    if not non_empty:
        return [[] for _ in documents]

    vectorizer = TfidfVectorizer(
        tokenizer=_unicode_tokenizer,
        token_pattern=None,
        ngram_range=(1, 2),
        max_features=3000,
        min_df=1,
    )
    matrix = vectorizer.fit_transform(normalized_docs)
    feature_names = vectorizer.get_feature_names_out()

    results: list[list[dict]] = []
    for idx, norm_doc in enumerate(normalized_docs):
        if not norm_doc.strip():
            results.append([])
            continue
        row = matrix.getrow(idx)
        token_counts = Counter(tokenize(norm_doc, language=langs[idx], remove_stopwords=False))
        pairs = sorted(zip(row.indices, row.data), key=lambda item: item[1], reverse=True)
        selected: list[dict] = []
        seen_roots: set[str] = set()
        for col_idx, score in pairs:
            term = str(feature_names[col_idx])
            if term in seen_roots or len(term) < 2:
                continue
            seen_roots.add(term)
            freq = token_counts.get(term, 1)
            selected.append(
                {
                    "keyword": term,
                    "tfidf_score": round(float(score), 4),
                    "frequency": int(freq),
                }
            )
            if len(selected) >= top_k:
                break
        results.append(selected)
    return results
