"""Descriptive statistics, smoothing, regression and correlation.

Pure functions over sequences of floats.  Empty-input behaviour is explicit:
summary statistics return ``None`` rather than raising, so analytics over a
brand-new journal degrade gracefully.
"""
from __future__ import annotations

import math
from collections import Counter
from typing import Sequence


def _clean(values: Sequence[float | None]) -> list[float]:
    return [float(v) for v in values if v is not None]


def mean(values: Sequence[float | None]) -> float | None:
    data = _clean(values)
    return sum(data) / len(data) if data else None


def median(values: Sequence[float | None]) -> float | None:
    data = sorted(_clean(values))
    if not data:
        return None
    mid = len(data) // 2
    if len(data) % 2:
        return data[mid]
    return (data[mid - 1] + data[mid]) / 2.0


def mode(values: Sequence[float | None]) -> float | None:
    data = _clean(values)
    if not data:
        return None
    counts = Counter(data)
    best = max(counts.values())
    return min(v for v, c in counts.items() if c == best)


def variance(values: Sequence[float | None], sample: bool = False) -> float | None:
    data = _clean(values)
    if len(data) < (2 if sample else 1):
        return None
    avg = sum(data) / len(data)
    divisor = len(data) - 1 if sample else len(data)
    return sum((v - avg) ** 2 for v in data) / divisor


def stdev(values: Sequence[float | None], sample: bool = False) -> float | None:
    var = variance(values, sample=sample)
    return math.sqrt(var) if var is not None else None


def percentile(values: Sequence[float | None], pct: float) -> float | None:
    """Linear-interpolation percentile; ``pct`` in [0, 100]."""
    if not (0 <= pct <= 100):
        raise ValueError("pct must be between 0 and 100")
    data = sorted(_clean(values))
    if not data:
        return None
    if len(data) == 1:
        return data[0]
    rank = (pct / 100.0) * (len(data) - 1)
    low = math.floor(rank)
    high = math.ceil(rank)
    if low == high:
        return data[int(rank)]
    fraction = rank - low
    return data[low] * (1 - fraction) + data[high] * fraction


def describe(values: Sequence[float | None]) -> dict[str, float | int | None]:
    data = _clean(values)
    if not data:
        return {"count": 0, "mean": None, "median": None, "mode": None,
                "min": None, "max": None, "range": None, "stdev": None,
                "p25": None, "p75": None, "iqr": None}
    p25 = percentile(data, 25)
    p75 = percentile(data, 75)
    return {
        "count": len(data),
        "mean": _r(mean(data)), "median": _r(median(data)), "mode": mode(data),
        "min": min(data), "max": max(data), "range": _r(max(data) - min(data)),
        "stdev": _r(stdev(data)), "p25": _r(p25), "p75": _r(p75),
        "iqr": _r((p75 or 0) - (p25 or 0)),
    }


def _r(value: float | None) -> float | None:
    return None if value is None else round(value, 4)


def rolling_average(values: Sequence[float | None], window: int) -> list[float | None]:
    """Trailing rolling mean; ``None`` until ``window`` values are available.

    ``None`` entries inside a window are skipped; a window with no real
    values yields ``None``.
    """
    if window < 1:
        raise ValueError("window must be >= 1")
    result: list[float | None] = []
    for index in range(len(values)):
        if index + 1 < window:
            result.append(None)
            continue
        window_values = _clean(values[index + 1 - window : index + 1])
        result.append(round(sum(window_values) / len(window_values), 4)
                      if window_values else None)
    return result


def exponential_smoothing(values: Sequence[float | None],
                          alpha: float = 0.3) -> list[float | None]:
    if not (0 < alpha <= 1):
        raise ValueError("alpha must be within (0, 1]")
    result: list[float | None] = []
    current: float | None = None
    for value in values:
        if value is None:
            result.append(current)
            continue
        current = float(value) if current is None else (
            alpha * float(value) + (1 - alpha) * current
        )
        result.append(round(current, 4))
    return result


def linear_regression(xs: Sequence[float], ys: Sequence[float]) -> dict:
    """Least-squares fit ``y = slope*x + intercept`` with R²."""
    if len(xs) != len(ys):
        raise ValueError("xs and ys must have equal length")
    n = len(xs)
    if n < 2:
        return {"slope": None, "intercept": None, "r_squared": None, "n": n}
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    sxx = sum((x - mean_x) ** 2 for x in xs)
    if sxx == 0:
        return {"slope": 0.0, "intercept": round(mean_y, 4),
                "r_squared": None, "n": n}
    slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys)) / sxx
    intercept = mean_y - slope * mean_x
    ss_tot = sum((y - mean_y) ** 2 for y in ys)
    ss_res = sum((y - (slope * x + intercept)) ** 2 for x, y in zip(xs, ys))
    r2 = None if ss_tot == 0 else 1.0 - ss_res / ss_tot
    return {"slope": round(slope, 6), "intercept": round(intercept, 4),
            "r_squared": _r(r2), "n": n}


def pearson(xs: Sequence[float | None], ys: Sequence[float | None]) -> float | None:
    pairs = [(float(x), float(y)) for x, y in zip(xs, ys)
             if x is not None and y is not None]
    if len(pairs) < 3:
        return None
    mean_x = sum(p[0] for p in pairs) / len(pairs)
    mean_y = sum(p[1] for p in pairs) / len(pairs)
    num = sum((x - mean_x) * (y - mean_y) for x, y in pairs)
    den = math.sqrt(sum((x - mean_x) ** 2 for x, _ in pairs)
                    * sum((y - mean_y) ** 2 for _, y in pairs))
    if den == 0:
        return None
    return round(num / den, 4)


def _ranks(values: list[float]) -> list[float]:
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        average_rank = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = average_rank
        i = j + 1
    return ranks


def spearman(xs: Sequence[float | None], ys: Sequence[float | None]) -> float | None:
    pairs = [(float(x), float(y)) for x, y in zip(xs, ys)
             if x is not None and y is not None]
    if len(pairs) < 3:
        return None
    return pearson(_ranks([p[0] for p in pairs]), _ranks([p[1] for p in pairs]))


def correlation_strength(r: float | None) -> str:
    if r is None:
        return "insufficient data"
    magnitude = abs(r)
    if magnitude >= 0.7:
        label = "strong"
    elif magnitude >= 0.4:
        label = "moderate"
    elif magnitude >= 0.2:
        label = "weak"
    else:
        label = "negligible"
    direction = "positive" if r > 0 else "negative" if r < 0 else "none"
    return f"{label} {direction}" if direction != "none" else label


def z_scores(values: Sequence[float | None]) -> list[float | None]:
    avg = mean(values)
    sd = stdev(values)
    if avg is None or not sd:
        return [None] * len(values)
    return [None if v is None else round((float(v) - avg) / sd, 4) for v in values]


def outliers(values: Sequence[float | None], threshold: float = 2.0) -> list[int]:
    """Indices whose |z-score| exceeds ``threshold``."""
    return [i for i, z in enumerate(z_scores(values))
            if z is not None and abs(z) > threshold]
