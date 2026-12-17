"""Core logic for the review triage workflow.

Steps: load reviews -> keep low ratings -> classify issue type -> route to a team
-> count issues per period -> flag spikes -> check accuracy against manual labels.
"""
from __future__ import annotations

import io
import json
import os
import re

import pandas as pd

CATEGORIES = [
    "Queues",
    "Crowds",
    "Price & value",
    "Transport",
    "Food & beverage",
    "Staff & service",
    "Booking & redemption",
    "Other",
]

# Keyword rules. Matching uses whole words, so "line" does not match "online".
KEYWORDS: dict[str, list[str]] = {
    "Queues": [
        "queue", "queues", "queued", "queuing", "line", "lines", "wait", "waited",
        "waiting", "fast pass", "fastpass", "express pass", "single rider",
    ],
    "Crowds": [
        "crowd", "crowds", "crowded", "overcrowded", "packed", "busy",
        "too many people", "full of people", "jam packed",
    ],
    "Price & value": [
        "expensive", "overpriced", "price", "prices", "pricey", "cost", "costs",
        "money", "value", "rip off", "rip-off", "not worth", "waste of money",
    ],
    "Transport": [
        "parking", "shuttle", "bus", "buses", "train", "taxi", "transport",
        "transportation", "traffic", "mtr", "station", "get there", "getting there",
    ],
    "Food & beverage": [
        "food", "restaurant", "restaurants", "meal", "meals", "drink", "drinks",
        "snack", "snacks", "lunch", "dinner", "burger", "coffee", "dining",
    ],
    "Staff & service": [
        "staff", "rude", "unfriendly", "employee", "employees", "cast member",
        "cast members", "service", "attitude", "unhelpful", "security",
    ],
    "Booking & redemption": [
        "ticket", "tickets", "booking", "booked", "online", "app", "entrance",
        "gate", "gates", "refund", "reservation", "voucher", "scan", "scanned",
    ],
}

# When two types match equally often, the earlier one in this list wins.
PRIORITY = [c for c in CATEGORIES if c != "Other"]

DEFAULT_ROUTING = pd.DataFrame(
    {
        "Issue type": CATEGORIES,
        "Team": [
            "Operations / Merchant",
            "Operations / Merchant",
            "Pricing / Merchant",
            "Mobility vertical",
            "Merchant",
            "Merchant",
            "Customer Service / Product",
            "Manual review",
        ],
    }
)

_PATTERNS = {
    cat: [(k, re.compile(r"\b" + re.escape(k) + r"\b", re.IGNORECASE)) for k in words]
    for cat, words in KEYWORDS.items()
}

COLUMN_CANDIDATES = {
    "id": ["review_id", "id", "reviewid"],
    "text": ["review_text", "text", "review", "content", "comment"],
    "rating": ["rating", "stars", "score"],
    "date": ["written_date", "year_month", "date", "review_date", "visit_date"],
    "park": ["branch", "park", "location_name", "attraction"],
}


def read_csv_any(data: bytes) -> pd.DataFrame:
    """Read a CSV file, trying common encodings (the Disneyland file is latin-1)."""
    for enc in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            return pd.read_csv(io.BytesIO(data), encoding=enc)
        except UnicodeDecodeError:
            continue
    raise ValueError("Could not read the file with utf-8 or latin-1 encoding.")


def normalize(df: pd.DataFrame, source: str = "") -> pd.DataFrame:
    """Map the file's columns onto id, text, rating, date and park."""
    lower = {c.lower().strip(): c for c in df.columns}
    out = pd.DataFrame(index=df.index)
    for key, names in COLUMN_CANDIDATES.items():
        col = next((lower[n] for n in names if n in lower), None)
        out[key] = df[col] if col is not None else None
    if out["text"].isna().all():
        raise ValueError(f"{source or 'File'}: no review text column found.")
    title_col = lower.get("title")
    if title_col is not None:  # Universal Studios file has a separate title
        out["text"] = df[title_col].fillna("").astype(str) + ". " + out["text"].fillna("").astype(str)
    if out["id"].isna().all():
        out["id"] = [f"{source or 'r'}-{i}" for i in range(len(df))]
    out["rating"] = pd.to_numeric(out["rating"], errors="coerce")
    out["date"] = pd.to_datetime(out["date"], errors="coerce", format="mixed")
    out["park"] = out["park"].fillna(source or "Unknown").astype(str).str.replace("_", " ")
    out["text"] = out["text"].fillna("").astype(str)
    out["id"] = out["id"].astype(str)
    return out


def classify_rule(text: str) -> tuple[str, str]:
    """Return the issue type with the most keyword hits, and the words that matched."""
    hits: dict[str, list[str]] = {}
    for cat, patterns in _PATTERNS.items():
        found = [word for word, p in patterns if p.search(text)]
        if found:
            hits[cat] = found
    if not hits:
        return "Other", ""
    best = max(hits, key=lambda c: (len(hits[c]), -PRIORITY.index(c)))
    return best, ", ".join(hits[best])


def classify_ai(texts: list[str], batch_size: int = 20) -> list[str]:
    """Classify with Claude. Needs ANTHROPIC_API_KEY set in the environment."""
    import anthropic  # imported here so the app runs without it

    client = anthropic.Anthropic()
    model = os.environ.get("ANTHROPIC_MODEL", "claude-haiku-5-5")
    labels: list[str] = []
    allowed = ", ".join(CATEGORIES)
    for start in range(0, len(texts), batch_size):
        batch = texts[start:start + batch_size]
        numbered = "\n".join(f"{i + 1}. {t[:1200]}" for i, t in enumerate(batch))
        prompt = (
            "Classify each theme park review below into exactly one main issue type. "
            f"Allowed types: {allowed}. "
            f"Reply with only a JSON array of {len(batch)} strings, in the same order.\n\n"
            + numbered
        )
        msg = client.messages.create(
            model=model, max_tokens=1024, messages=[{"role": "user", "content": prompt}]
        )
        raw = msg.content[0].text.strip()
        raw = raw[raw.find("["): raw.rfind("]") + 1]
        try:
            result = json.loads(raw)
        except json.JSONDecodeError:
            result = []
        result = [r if r in CATEGORIES else "Other" for r in result]
        result += ["Other"] * (len(batch) - len(result))
        labels.extend(result[: len(batch)])
    return labels


def route(df: pd.DataFrame, routing: pd.DataFrame) -> pd.DataFrame:
    mapping = dict(zip(routing["Issue type"], routing["Team"]))
    df = df.copy()
    df["team"] = df["issue_type"].map(mapping).fillna("Manual review")
    return df


def add_period(df: pd.DataFrame, freq: str = "M") -> pd.DataFrame:
    df = df.copy()
    df["period"] = df["date"].dt.to_period(freq).astype(str)
    df.loc[df["date"].isna(), "period"] = "No date"
    return df


def detect_spikes(df: pd.DataFrame, window: int = 4, ratio: float = 1.5, min_count: int = 3) -> pd.DataFrame:
    """Flag periods where an issue type exceeds `ratio` times its average of the previous `window` periods."""
    dated = df[df["period"] != "No date"]
    if dated.empty:
        return pd.DataFrame(columns=["period", "issue_type", "count", "baseline", "ratio"])
    counts = dated.groupby(["period", "issue_type"]).size().unstack(fill_value=0).sort_index()
    baseline = counts.shift(1).rolling(window, min_periods=window).mean()
    flags = (counts >= min_count) & (counts > baseline * ratio)
    rows = []
    for period, cat in zip(*flags.values.nonzero()):
        p, c = counts.index[period], counts.columns[cat]
        base = baseline.loc[p, c]
        rows.append({"period": p, "issue_type": c, "count": int(counts.loc[p, c]),
                     "baseline": round(float(base), 1), "ratio": round(float(counts.loc[p, c] / base), 1) if base else None})
    return pd.DataFrame(rows).sort_values(["period", "issue_type"]).reset_index(drop=True)


def accuracy(df: pd.DataFrame, labels: pd.DataFrame) -> tuple[float, int, pd.DataFrame]:
    """Compare predicted issue types with manual labels (columns: id, label)."""
    lower = {c.lower(): c for c in labels.columns}
    labels = labels.rename(columns={lower.get("id", "id"): "id", lower.get("label", "label"): "label"})
    merged = df.merge(labels[["id", "label"]].astype(str), on="id", how="inner")
    if merged.empty:
        return 0.0, 0, pd.DataFrame()
    acc = float((merged["issue_type"] == merged["label"]).mean())
    confusion = pd.crosstab(merged["label"], merged["issue_type"], rownames=["Manual label"], colnames=["Predicted"])
    return acc, len(merged), confusion
