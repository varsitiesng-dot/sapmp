"""
Plagiarism / similarity detection engine.

Design note on AI approach
---------------------------
The original proposal specifies Sentence-BERT (SBERT) transformer embeddings
for semantic similarity. That model stack (PyTorch + transformer weights) is
too heavy for this environment's disk budget, so this implementation swaps
in two lighter but genuinely complementary similarity signals that were
*also* named explicitly in the proposal's own tech-stack section:

  1. TF-IDF + cosine similarity  -> lexical/keyword-level overlap
  2. Character n-gram TF-IDF + cosine similarity -> catches paraphrasing,
     reordering, and light rewording better than word-level TF-IDF alone,
     approximating what the semantic layer is meant to catch.

The two scores are blended into one "overall_score", and the module is
written so a real SBERT/sentence-transformers backend can be dropped in
later (see `semantic_similarity()`) without touching any calling code,
swap that one function's internals and everything upstream keeps working.
"""
from dataclasses import dataclass, field
from typing import List, Optional

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.services.text_extraction import preprocess, split_into_sections


@dataclass
class SectionMatch:
    query_excerpt: str
    matched_excerpt: str
    score: float


@dataclass
class SimilarityResult:
    document_id: int
    overall_score: float
    tfidf_score: float
    semantic_score: float
    matched_sections: List[SectionMatch] = field(default_factory=list)


def lexical_similarity(text_a: str, text_b: str) -> float:
    """Word-level TF-IDF cosine similarity (lexical overlap)."""
    a, b = preprocess(text_a), preprocess(text_b)
    if not a.strip() or not b.strip():
        return 0.0
    vectorizer = TfidfVectorizer()
    try:
        matrix = vectorizer.fit_transform([a, b])
    except ValueError:
        return 0.0
    return float(cosine_similarity(matrix[0], matrix[1])[0][0])


def semantic_similarity(text_a: str, text_b: str) -> float:
    """
    Approximated semantic similarity using character n-gram TF-IDF.
    Catches paraphrased/reworded content better than pure word overlap
    since it is robust to synonym swaps and minor rewording at the
    sub-word level. Serves as the stand-in for the SBERT embedding
    comparison described in the proposal.
    """
    a, b = preprocess(text_a), preprocess(text_b)
    if not a.strip() or not b.strip():
        return 0.0
    vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5))
    try:
        matrix = vectorizer.fit_transform([a, b])
    except ValueError:
        return 0.0
    return float(cosine_similarity(matrix[0], matrix[1])[0][0])


def blended_score(tfidf_score: float, semantic_score: float) -> float:
    """Weighted blend favoring the semantic-style signal slightly, matching
    the proposal's emphasis on catching paraphrased/rewritten content."""
    return round(0.4 * tfidf_score + 0.6 * semantic_score, 4)


def find_matching_sections(text_a: str, text_b: str, top_k: int = 3,
                            min_score: float = 0.35) -> List[SectionMatch]:
    """Compare document A section-by-section against document B and return
    the most similar paragraph pairs, for highlighting in the report."""
    sections_a = split_into_sections(text_a)
    sections_b = split_into_sections(text_b)
    if not sections_a or not sections_b:
        return []

    matches = []
    for sec_a in sections_a:
        best_score = 0.0
        best_sec_b = None
        for sec_b in sections_b:
            score = semantic_similarity(sec_a, sec_b)
            if score > best_score:
                best_score = score
                best_sec_b = sec_b
        if best_sec_b and best_score >= min_score:
            matches.append(SectionMatch(
                query_excerpt=sec_a[:280],
                matched_excerpt=best_sec_b[:280],
                score=round(best_score, 4),
            ))

    matches.sort(key=lambda m: m.score, reverse=True)
    return matches[:top_k]


def compare_against_corpus(query_text: str, corpus: List[dict]) -> Optional[SimilarityResult]:
    """
    Compare `query_text` against a corpus of existing documents.
    `corpus` is a list of dicts: {"document_id": int, "text": str}.
    Returns the single best (highest-scoring) match, or None if corpus is empty.
    """
    if not corpus:
        return None

    best: Optional[SimilarityResult] = None
    for entry in corpus:
        doc_id = entry["document_id"]
        candidate_text = entry["text"] or ""
        if not candidate_text.strip():
            continue

        tfidf = lexical_similarity(query_text, candidate_text)
        semantic = semantic_similarity(query_text, candidate_text)
        overall = blended_score(tfidf, semantic)

        if best is None or overall > best.overall_score:
            sections = find_matching_sections(query_text, candidate_text)
            best = SimilarityResult(
                document_id=doc_id,
                overall_score=overall,
                tfidf_score=round(tfidf, 4),
                semantic_score=round(semantic, 4),
                matched_sections=sections,
            )

    return best


def classify_score(score: float, high: float = 0.75, medium: float = 0.45) -> str:
    """Map a numeric similarity score to a human-readable risk band."""
    if score >= high:
        return "high"
    if score >= medium:
        return "medium"
    return "low"
