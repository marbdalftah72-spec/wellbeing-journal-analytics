"""Transparent lexicon-based sentiment analysis for reflection text.

The scorer is intentionally simple and auditable: a word list with weights,
negation flipping within a small window, and intensifier scaling.  It is a
journaling aid (spotting language patterns over time), not a clinical tool.
"""
from __future__ import annotations

import re
from collections import Counter

POSITIVE: dict[str, float] = {
    "happy": 2, "joy": 2, "joyful": 2, "grateful": 2, "gratitude": 2,
    "calm": 1.5, "peaceful": 2, "relaxed": 1.5, "proud": 2, "hopeful": 1.5,
    "hope": 1, "love": 2, "loved": 2, "great": 2, "good": 1, "wonderful": 2.5,
    "amazing": 2.5, "excellent": 2.5, "energized": 2, "energetic": 1.5,
    "focused": 1.5, "productive": 1.5, "confident": 2, "content": 1.5,
    "smile": 1.5, "laugh": 1.5, "fun": 1.5, "enjoy": 1.5, "enjoyed": 1.5,
    "beautiful": 2, "bright": 1, "rested": 1.5, "refreshed": 1.5,
    "motivated": 2, "inspired": 2, "kind": 1.5, "warm": 1, "safe": 1.5,
    "better": 1, "best": 2, "win": 1.5, "success": 2, "progress": 1.5,
    "thankful": 2, "blessed": 2, "cheerful": 2, "optimistic": 2,
}
NEGATIVE: dict[str, float] = {
    "sad": -2, "unhappy": -2, "anxious": -2, "anxiety": -2, "stressed": -2,
    "stress": -1.5, "tired": -1.5, "exhausted": -2.5, "angry": -2,
    "frustrated": -2, "worried": -2, "worry": -1.5, "lonely": -2,
    "overwhelmed": -2.5, "bad": -1, "terrible": -2.5, "awful": -2.5,
    "pain": -2, "sick": -2, "ill": -1.5, "hurt": -2, "cry": -2,
    "afraid": -2, "fear": -2, "scared": -2, "hopeless": -2.5,
    "depressed": -2.5, "down": -1, "low": -1, "difficult": -1,
    "hard": -0.5, "struggle": -1.5, "failed": -2, "failure": -2,
    "guilty": -2, "ashamed": -2, "irritated": -1.5, "annoyed": -1.5,
    "bored": -1, "restless": -1.5, "sleepless": -2, "tense": -1.5,
}
NEGATIONS = {"not", "no", "never", "n't", "cannot", "can't", "don't",
             "didn't", "isn't", "wasn't", "hardly", "barely"}
INTENSIFIERS = {"very": 1.5, "really": 1.4, "so": 1.3, "extremely": 1.8,
                "incredibly": 1.8, "quite": 1.2, "super": 1.5}
STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "to", "of", "in", "on", "at",
    "for", "with", "was", "is", "it", "i", "my", "me", "we", "this",
    "that", "today", "day", "had", "have", "has", "were", "are", "be",
    "been", "so", "very", "just", "about", "after", "before", "then",
    "than", "too", "also", "from", "by", "as", "all", "some", "more",
}

_TOKEN_RE = re.compile(r"[a-z]+(?:'[a-z]+)?")


def tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def analyze_sentiment(text: str) -> dict:
    """Score ``text``; returns raw score, normalized score and label.

    ``normalized`` is in [-1, 1] (score per sentiment-bearing token,
    squashed).  Labels: positive / negative / neutral / mixed.
    """
    tokens = tokenize(text or "")
    if not tokens:
        return {"score": 0.0, "normalized": 0.0, "label": "neutral",
                "positive_hits": 0, "negative_hits": 0, "tokens": 0,
                "matched": []}
    score = 0.0
    positive_hits = negative_hits = 0
    matched: list[dict] = []
    for index, token in enumerate(tokens):
        weight = POSITIVE.get(token, NEGATIVE.get(token))
        if weight is None:
            continue
        scale = 1.0
        window = tokens[max(0, index - 3):index]
        for prior in window:
            if prior in INTENSIFIERS:
                scale *= INTENSIFIERS[prior]
        negated = any(prior in NEGATIONS for prior in window)
        contribution = weight * scale * (-1 if negated else 1)
        score += contribution
        if contribution > 0:
            positive_hits += 1
        else:
            negative_hits += 1
        matched.append({"word": token, "weight": round(contribution, 2),
                        "negated": negated})
    hits = positive_hits + negative_hits
    normalized = 0.0 if hits == 0 else max(-1.0, min(1.0, score / (hits * 2.0)))
    if positive_hits and negative_hits and abs(normalized) < 0.2:
        label = "mixed"
    elif normalized > 0.1:
        label = "positive"
    elif normalized < -0.1:
        label = "negative"
    else:
        label = "neutral"
    return {"score": round(score, 2), "normalized": round(normalized, 4),
            "label": label, "positive_hits": positive_hits,
            "negative_hits": negative_hits, "tokens": len(tokens),
            "matched": matched}


def keywords(texts: list[str], limit: int = 15) -> list[dict]:
    """Most frequent meaningful words across ``texts``."""
    counter: Counter[str] = Counter()
    for text in texts:
        for token in tokenize(text or ""):
            if token not in STOPWORDS and len(token) > 2:
                counter[token] += 1
    return [{"word": word, "count": count}
            for word, count in counter.most_common(limit)]


def sentiment_series(entries: list) -> list[dict]:
    """Per-entry sentiment for entries that have notes."""
    series = []
    for entry in entries:
        if entry.notes:
            result = analyze_sentiment(entry.notes)
            series.append({"date": entry.date,
                           "normalized": result["normalized"],
                           "label": result["label"]})
    return series
