"""
AI-based project topic recommendation.

Given a proposed title, this module:
  - finds the most similar existing/approved topics (so a student can see
    what's already been done)
  - flags whether the title looks too close to something existing
  - suggests under-researched keyword areas by looking at which common
    domain keywords appear rarely across the approved-topic corpus
"""
from collections import Counter
from typing import List

from app.services.plagiarism import lexical_similarity, semantic_similarity, blended_score
from app.services.text_extraction import preprocess

DOMAIN_KEYWORDS = [
    "machine learning", "artificial intelligence", "web", "mobile",
    "database", "security", "network", "cloud", "iot", "blockchain",
    "data mining", "computer vision", "natural language processing",
    "automation", "e-commerce", "management system", "recommendation",
    "detection", "monitoring", "analytics", "cybersecurity",
]


def find_similar_topics(proposed_title: str, existing_topics: List[dict], top_k: int = 5):
    """
    existing_topics: list of {"id": int, "title": str}
    Returns list of {"id", "title", "score"} sorted by similarity, highest first.
    """
    results = []
    for t in existing_topics:
        title = t.get("title", "")
        if not title.strip():
            continue
        tfidf = lexical_similarity(proposed_title, title)
        semantic = semantic_similarity(proposed_title, title)
        score = blended_score(tfidf, semantic)
        results.append({"id": t["id"], "title": title, "score": round(score, 4)})

    results.sort(key=lambda r: r["score"], reverse=True)
    return results[:top_k]


def suggest_alternative_titles(proposed_title: str, closest_match: str) -> List[str]:
    """
    Generate simple rule-based rephrasing suggestions when a title is too
    close to an existing one, nudging toward a distinct angle or scope.
    """
    base = proposed_title.strip().rstrip(".")
    suggestions = [
        f"{base}: A Comparative Study Using Alternative Techniques",
        f"Enhancing {base} with Additional Features for {_pick_context(base)}",
        f"A Case Study Approach to {base}",
    ]
    return suggestions


def _pick_context(base: str) -> str:
    lowered = base.lower()
    if "student" in lowered or "academic" in lowered:
        return "Departmental Use"
    if "hospital" in lowered or "health" in lowered:
        return "Clinical Workflow Optimization"
    return "Real-World Deployment"


def identify_underresearched_areas(existing_topics: List[dict]) -> List[str]:
    """
    Naive frequency analysis: which domain keywords appear least often
    across the archive of existing/approved topics. Returned in ascending
    frequency order (rarest first == most under-researched).
    """
    corpus_text = " ".join(preprocess(t.get("title", "")) for t in existing_topics)
    counts = Counter()
    for kw in DOMAIN_KEYWORDS:
        kw_processed = preprocess(kw)
        counts[kw] = corpus_text.count(kw_processed.replace(" ", ""))

    ranked = sorted(counts.items(), key=lambda kv: kv[1])
    return [kw for kw, _ in ranked[:6]]
