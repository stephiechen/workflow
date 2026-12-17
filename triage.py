"""Core logic for the review triage workflow.

Steps: load reviews -> keep low ratings -> classify issue type -> route to a team
-> count issues per period -> flag spikes -> score merchant health -> check accuracy.

Two taxonomies are built in:
  "Experiences"  tours, water and outdoor activities, cultural experiences, spas
  "Theme parks"  the original taxonomy for the Kaggle Disneyland / Universal files
"""
from __future__ import annotations

import io
import json
import os
import re
from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class Taxonomy:
    name: str
    domain: str                      # used in the AI prompt
    keywords: dict[str, list[str]]   # issue type -> keywords, in tie-break priority order
    teams: dict[str, str]            # issue type -> owning team
    severity: dict[str, int]         # issue type -> weight used in merchant health (1-5)

    @property
    def categories(self) -> list[str]:
        return list(self.keywords) + ["Other"]


EXPERIENCES = Taxonomy(
    name="Experiences",
    domain="travel experience (tour, water or outdoor activity, cultural experience, spa)",
    keywords={
        # Safety comes first so it wins ties: a missed safety issue costs the most.
        "Safety concern": [
            "unsafe", "not safe", "safety", "dangerous", "injury", "injured", "hurt", "first aid",
            "life jacket", "harness", "equipment broken", "no briefing", "accident",
        ],
        "Meeting point & pickup": [
            "meeting point", "pickup", "pick up", "picked up", "driver", "hotel transfer",
            "could not find", "couldn't find", "location pin", "no sign", "wrong hotel",
        ],
        "Booking & redemption": [
            "voucher", "confirmation", "booking", "qr code", "scan", "redeem", "refund",
            "not on the list", "reservation", "counter",
        ],
        "Not as described": [
            "not as described", "misleading", "photos", "pictures", "description", "listing",
            "advertised", "skipped", "shorter than",
        ],
        "Weather & cancellation": [
            "weather", "rain", "wind", "waves", "typhoon", "storm", "cancelled", "canceled",
            "rescheduled", "rescheduling", "choppy",
        ],
        "Guide & instructor": [
            "guide", "instructor", "teacher", "host", "coach", "divemaster", "captain",
        ],
        "Time slot & capacity": [
            "slot", "overbooked", "fully booked", "group size", "too many people", "sold out",
            "session", "crowded",
        ],
        "Language": [
            "english", "language", "translation", "could not understand", "couldn't understand",
            "only japanese", "only korean", "only thai", "only chinese",
        ],
        "Price & value": [
            "expensive", "overpriced", "not worth", "hidden fee", "extra charge", "price",
            "value", "rip off", "rip-off",
        ],
    },
    teams={
        "Safety concern": "BD + Trust & Safety (escalate)",
        "Meeting point & pickup": "Operations / Merchant",
        "Booking & redemption": "Customer Service / Product",
        "Not as described": "Content / BD",
        "Weather & cancellation": "Operations / Customer Service",
        "Guide & instructor": "BD (merchant quality)",
        "Time slot & capacity": "Supply / Product (availability)",
        "Language": "BD (merchant quality)",
        "Price & value": "Pricing / BD",
        "Other": "Manual review",
    },
    severity={
        "Safety concern": 5,
        "Meeting point & pickup": 3,
        "Booking & redemption": 3,
        "Not as described": 3,
        "Weather & cancellation": 2,
        "Guide & instructor": 2,
        "Time slot & capacity": 2,
        "Language": 1,
        "Price & value": 1,
        "Other": 1,
    },
)

THEME_PARKS = Taxonomy(
    name="Theme parks",
    domain="theme park",
    keywords={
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
    },
    teams={
        "Queues": "Operations / Merchant",
        "Crowds": "Operations / Merchant",
        "Price & value": "Pricing / Merchant",
        "Transport": "Mobility vertical",
        "Food & beverage": "Merchant",
        "Staff & service": "Merchant",
        "Booking & redemption": "Customer Service / Product",
        "Other": "Manual review",
    },
    severity={
        "Queues": 2, "Crowds": 1, "Price & value": 1, "Transport": 1,
        "Food & beverage": 1, "Staff & service": 2, "Booking & redemption": 3, "Other": 1,
    },
)

TAXONOMIES = {t.name: t for t in (EXPERIENCES, THEME_PARKS)}

# Kept for backward compatibility with the original single-taxonomy version.
CATEGORIES = THEME_PARKS.categories
KEYWORDS = THEME_PARKS.keywords


def default_routing(tax: Taxonomy) -> pd.DataFrame:
    return pd.DataFrame({
        "Issue type": tax.categories,
        "Team": [tax.teams[c] for c in tax.categories],
        "Severity": [tax.severity[c] for c in tax.categories],
    })


_PATTERN_CACHE: dict[str, dict[str, list[tuple[str, re.Pattern]]]] = {}


def _patterns(tax: Taxonomy):
    # Matching uses whole words, so "line" does not match "online".
    if tax.name not in _PATTERN_CACHE:
        _PATTERN_CACHE[tax.name] = {
            cat: [(k, re.compile(r"\b" + re.escape(k) + r"\b", re.IGNORECASE)) for k in words]
            for cat, words in tax.keywords.items()
        }
    return _PATTERN_CACHE[tax.name]


COLUMN_CANDIDATES = {
    "id": ["review_id", "id", "reviewid"],
    "text": ["review_text", "text", "review", "content", "comment"],
    "rating": ["rating", "stars", "score"],
    "date": ["written_date", "year_month", "date", "review_date", "visit_date"],
    "location": ["branch", "park", "location_name", "attraction", "city"],
    "merchant": ["merchant", "merchant_name", "operator", "vendor", "supplier"],
    "category": ["category", "activity_category", "vertical"],
    "activity": ["activity", "activity_name", "product", "product_name"],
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
    """Map the file's columns onto id, text, rating, date, location, merchant, category and activity."""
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
    out["location"] = out["location"].fillna(source or "Unknown").astype(str).str.replace("_", " ")
    # Files without a merchant column (the Kaggle park files) use the park as the merchant.
    out["merchant"] = out["merchant"].fillna(out["location"]).astype(str)
    out["category"] = out["category"].fillna("").astype(str)
    out["activity"] = out["activity"].fillna("").astype(str)
    out["text"] = out["text"].fillna("").astype(str)
    out["id"] = out["id"].astype(str)
    return out


def classify_rule(text: str, tax: Taxonomy = EXPERIENCES) -> tuple[str, str]:
    """Return the issue type with the most keyword hits, and the words that matched."""
    pats = _patterns(tax)
    order = list(tax.keywords)
    hits: dict[str, list[str]] = {}
    for cat, patterns in pats.items():
        found = [word for word, p in patterns if p.search(text)]
        if found:
            hits[cat] = found
    if not hits:
        return "Other", ""
    best = max(hits, key=lambda c: (len(hits[c]), -order.index(c)))
    return best, ", ".join(hits[best])


def classify_ai(texts: list[str], tax: Taxonomy = EXPERIENCES, batch_size: int = 20) -> list[str]:
    """Classify with Claude. Needs ANTHROPIC_API_KEY set in the environment."""
    import anthropic  # imported here so the app runs without it

    client = anthropic.Anthropic()
    model = os.environ.get("ANTHROPIC_MODEL", "claude-haiku-5-5")
    cats = tax.categories
    labels: list[str] = []
    allowed = ", ".join(cats)
    for start in range(0, len(texts), batch_size):
        batch = texts[start:start + batch_size]
        numbered = "\n".join(f"{i + 1}. {t[:1200]}" for i, t in enumerate(batch))
        prompt = (
            f"Classify each {tax.domain} review below into exactly one main issue type. "
            f"Allowed types: {allowed}. "
            + ("If a review mentions any risk to physical safety, choose 'Safety concern'. "
               if "Safety concern" in cats else "")
            + f"Reply with only a JSON array of {len(batch)} strings, in the same order.\n\n"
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
        result = [r if r in cats else "Other" for r in result]
        result += ["Other"] * (len(batch) - len(result))
        labels.extend(result[: len(batch)])
    return labels


def route(df: pd.DataFrame, routing: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["team"] = df["issue_type"].map(dict(zip(routing["Issue type"], routing["Team"]))).fillna("Manual review")
    if "Severity" in routing:
        sev = dict(zip(routing["Issue type"], pd.to_numeric(routing["Severity"], errors="coerce")))
        df["severity"] = df["issue_type"].map(sev).fillna(1)
    else:
        df["severity"] = 1
    return df


def add_period(df: pd.DataFrame, freq: str = "M") -> pd.DataFrame:
    df = df.copy()
    df["period"] = df["date"].dt.to_period(freq).astype(str)
    df.loc[df["date"].isna(), "period"] = "No date"
    return df


def detect_spikes(df: pd.DataFrame, window: int = 4, ratio: float = 1.5, min_count: int = 3) -> pd.DataFrame:
    """Flag periods where an issue type exceeds `ratio` times its average of the previous `window` periods."""
    cols = ["period", "issue_type", "count", "baseline", "ratio"]
    dated = df[df["period"] != "No date"]
    if dated.empty:
        return pd.DataFrame(columns=cols)
    counts = dated.groupby(["period", "issue_type"]).size().unstack(fill_value=0).sort_index()
    baseline = counts.shift(1).rolling(window, min_periods=window).mean()
    flags = (counts >= min_count) & (counts > baseline * ratio)
    rows = []
    for period, cat in zip(*flags.values.nonzero()):
        p, c = counts.index[period], counts.columns[cat]
        base = baseline.loc[p, c]
        rows.append({"period": p, "issue_type": c, "count": int(counts.loc[p, c]),
                     "baseline": round(float(base), 1), "ratio": round(float(counts.loc[p, c] / base), 1) if base else None})
    if not rows:
        return pd.DataFrame(columns=cols)
    return pd.DataFrame(rows).sort_values(["period", "issue_type"]).reset_index(drop=True)


# ---------- Merchant health ----------

STATUS_ORDER = {"Intervene": 0, "Watch": 1, "Normal": 2}


def merchant_health(
    neg: pd.DataFrame,
    all_reviews: pd.DataFrame,
    merchants: pd.DataFrame | None = None,
    intervene_index: float = 3.0,
    watch_index: float = 1.7,
    trend_ratio: float = 2.0,
    min_recent: int = 3,
    critical_types: tuple[str, ...] = ("Safety concern",),
    recent_periods: int = 2,
) -> pd.DataFrame:
    """Score each merchant and assign a status.

    neg          classified negative reviews (needs merchant, issue_type, severity, period)
    all_reviews  every loaded review, used as the volume base when booking counts are missing
    merchants    optional table with Merchant and Monthly_Bookings columns

    score  = severity-weighted negative reviews per 100 bookings (or per 100 reviews
             when booking counts are not available)
    index  = score / median score of all merchants, so the same thresholds work for
             both bases (1.0 = a typical merchant)
    trend  = negative reviews in the latest period / average of the earlier periods

    Status:
      Intervene  a critical issue (e.g. safety) in the last `recent_periods` periods,
                 or index >= intervene_index,
                 or rising (trend >= trend_ratio with at least `min_recent` in the latest period)
                 while the index is already >= watch_index
      Watch      index >= watch_index, or rising from a low base
      Normal     everything else
    """
    dated = neg[neg["period"] != "No date"]
    periods = sorted(dated["period"].unique())
    n_periods = max(len(periods), 1)
    recent = set(periods[-recent_periods:])

    base = all_reviews.groupby("merchant").size().rename("reviews")
    volume = base.astype(float)
    basis = "reviews"
    if merchants is not None and not merchants.empty:
        lower = {c.lower(): c for c in merchants.columns}
        mcol, bcol = lower.get("merchant"), lower.get("monthly_bookings")
        if mcol and bcol:
            bookings = merchants.set_index(mcol)[bcol].astype(float) * n_periods
            volume = bookings.reindex(base.index).fillna(volume)
            basis = "bookings"

    rows = []
    for m, g in neg.groupby("merchant"):
        vol = float(volume.get(m, len(g))) or 1.0
        by_period = g[g["period"] != "No date"].groupby("period").size().reindex(periods, fill_value=0)
        last = int(by_period.iloc[-1]) if len(by_period) else 0
        earlier = by_period.iloc[:-1]
        prev_avg = float(earlier.mean()) if len(earlier) else 0.0
        top = g["issue_type"].value_counts()
        if len(top) > 1 and top.index[0] == "Other":  # name a real issue when there is one
            top = top.drop("Other")
        critical = g[g["issue_type"].isin(critical_types) & g["period"].isin(recent)]
        rows.append({
            "merchant": m,
            "category": g["category"].iloc[0] if "category" in g else "",
            "activity": g["activity"].iloc[0] if "activity" in g else "",
            "location": g["location"].iloc[0] if "location" in g else "",
            "negative_reviews": len(g),
            "score": g["severity"].sum() / vol * 100,
            "latest_period": last,
            "prev_avg": prev_avg,
            "top_issue": top.index[0],
            "top_issue_share": top.iloc[0] / len(g),
            "owner": g.loc[g["issue_type"] == top.index[0], "team"].iloc[0],
            "_critical": f"{len(critical)} critical report(s): {', '.join(sorted(critical['issue_type'].unique()))}"
                         if len(critical) else "",
        })
    if not rows:
        return pd.DataFrame()
    out = pd.DataFrame(rows)
    median = float(out["score"].median()) or 1.0
    out["index"] = out["score"] / median

    statuses, whys = [], []
    for r in out.to_dict("records"):
        trend = r["latest_period"] / r["prev_avg"] if r["prev_avg"] > 0 else (float("inf") if r['latest_period'] else 0.0)
        trend_txt = "new" if r["prev_avg"] == 0 else f"{trend:.1f}×"
        reasons = [r["_critical"]] if r["_critical"] else []
        if r["index"] >= intervene_index:
            reasons.append(f"{r['index']:.1f}× the median merchant")
        if trend >= trend_ratio and r["latest_period"] >= min_recent and r["index"] >= watch_index:
            reasons.append(f"rising: latest period {r['latest_period']} vs avg {r['prev_avg']:.1f} ({trend_txt})")
        if reasons:
            statuses.append("Intervene")
        else:
            if r["index"] >= watch_index:
                reasons.append(f"{r['index']:.1f}× the median merchant")
            if trend >= trend_ratio and r["latest_period"] >= min_recent:
                reasons.append(f"rising: latest period {r['latest_period']} vs avg {r['prev_avg']:.1f} ({trend_txt})")
            statuses.append("Watch" if reasons else "Normal")
        whys.append("; ".join(reasons))
    out.insert(0, "status", statuses)
    out["why"] = whys
    score_col = f"score_per_100_{basis}"
    out = out.rename(columns={"score": score_col}).drop(columns="_critical")
    out = out[["status", "merchant", "category", "activity", "location", "negative_reviews", score_col, "index",
               "latest_period", "prev_avg", "top_issue", "top_issue_share", "owner", "why"]]
    out["_o"] = out["status"].map(STATUS_ORDER)
    out = out.sort_values(["_o", "index"], ascending=[True, False]).drop(columns="_o").reset_index(drop=True)
    out.attrs["basis"] = basis
    out.attrs["median"] = median
    return out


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
