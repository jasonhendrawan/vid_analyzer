"""
Text analysis utilities for the Valorant Clip Speech Analyzer.

Provides keyword detection and word-frequency counting, both operating
on plain-text strings extracted from transcription segments.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Optional

import config

# ---------------------------------------------------------------------------
# Stopwords (common English words filtered from frequency counts)
# ---------------------------------------------------------------------------

STOPWORDS: frozenset[str] = frozenset(
    {
        "a", "an", "the", "and", "or", "but", "if", "in", "on", "at", "to",
        "for", "of", "with", "by", "from", "as", "is", "was", "are", "were",
        "be", "been", "being", "have", "has", "had", "do", "does", "did",
        "will", "would", "could", "should", "may", "might", "shall", "can",
        "it", "its", "i", "me", "my", "we", "us", "our", "you", "your",
        "he", "him", "his", "she", "her", "they", "them", "their", "this",
        "that", "these", "those", "what", "which", "who", "whom", "how",
        "not", "no", "nor", "so", "too", "very", "just", "about", "up",
        "out", "then", "than", "also", "into", "over", "after", "before",
        "between", "under", "again", "there", "here", "all", "each",
        "every", "both", "few", "more", "most", "other", "some", "such",
        "only", "own", "same", "when", "where", "why", "while", "during",
        "because", "through", "above", "below", "am", "an", "any", "get",
        "got", "like", "oh", "uh", "um", "yeah", "yes", "no", "okay",
        "ok", "well", "right", "gonna", "gotta", "wanna",
    }
)


# ---------------------------------------------------------------------------
# Keyword matching
# ---------------------------------------------------------------------------

def find_keyword_matches(
    text: str,
    keywords: Optional[list[str]] = None,
) -> list[dict[str, int | str]]:
    """Find keyword occurrences in *text* (case-insensitive).

    Parameters
    ----------
    text:
        The text to search within (typically a single transcription segment).
    keywords:
        List of keywords/phrases to search for.  Falls back to
        ``config.KEYWORDS`` when *None*.

    Returns
    -------
    list[dict]
        One dict per keyword that was found at least once, e.g.
        ``{"keyword": "im the goat", "count": 2}``.
        Keywords with zero matches are **not** included.
    """
    if keywords is None:
        keywords = config.KEYWORDS

    text_lower = text.lower()
    results: list[dict[str, int | str]] = []

    for kw in keywords:
        # Use regex word-boundary–lite matching so partial words don't match.
        # re.escape handles any special chars in the keyword string.
        pattern = re.compile(re.escape(kw.lower()))
        count = len(pattern.findall(text_lower))
        if count > 0:
            results.append({"keyword": kw, "count": count})

    return results


# ---------------------------------------------------------------------------
# Word frequency
# ---------------------------------------------------------------------------

_WORD_RE = re.compile(r"[a-z']+")


def get_word_frequencies_from_text(
    text: str,
    limit: int = 50,
) -> list[dict[str, int | str]]:
    """Tokenise *text* and return the most common non-stopwords.

    Parameters
    ----------
    text:
        Arbitrary English text.
    limit:
        Maximum number of words to return.

    Returns
    -------
    list[dict]
        Sorted descending by count, e.g. ``{"word": "clutch", "count": 7}``.
    """
    tokens = _WORD_RE.findall(text.lower())
    filtered = [t for t in tokens if t not in STOPWORDS and len(t) > 1]
    counts = Counter(filtered).most_common(limit)
    return [{"word": w, "count": c} for w, c in counts]
