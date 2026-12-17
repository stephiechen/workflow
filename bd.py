"""Rule checks for the BD operations datasets in bd_data/.

Each check takes a table, applies the rules in RULES, and returns the table with a
`flag_codes` column (a list of flag codes, empty when the row passes). The rules are the
ones written in the portfolio deck; change them here and every view follows.
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path

import pandas as pd

DATA = Path(__file__).parent / "bd_data"
AS_OF = dt.date(2026, 12, 14)  # the Monday the demo data is "as of"

RULES = {
    "campaign_max_discount": 30,      # %
    "campaign_min_margin": 12,        # %
    "campaign_delist_hours": 24,      # after the end date
    "supply_products_vs_median": 0.5, # flag below half the category median
    "supply_bookable_gap": 15,        # points below the median bookable share
    "supply_max_price_index": 110,
    "request_due_days": 5,
    "request_stale_days": 3,          # no update for this long while open
    "issue_high_severity": 4,
}
EFFORT_WEIGHT = {"S": 1, "M": 2, "L": 3}

FLAGS = {  # code -> (English, Chinese)
    "discount": ("Discount over limit", "折扣超限"),
    "margin": ("Margin too low", "毛利過低"),
    "not_delisted": ("Ended, still live", "到期未下架"),
    "missing_field": ("Required field missing", "必填缺漏"),
    "few_products": ("Too few products", "商品太少"),
    "low_bookable": ("Low bookable share", "可訂率低"),
    "high_price": ("Priced above competitors", "價格偏高"),
    "overdue": ("Overdue", "逾期"),
    "stale": ("No update in 3+ days", "3 天未更新"),
    "high_severity": ("High severity", "高嚴重度"),
    "unassigned": ("No owner", "未指派負責人"),
}


def flag_text(codes: list[str], lang: str) -> str:
    i = 1 if lang == "zh" else 0
    return ("、" if lang == "zh" else "; ").join(FLAGS[c][i] for c in codes)


def load(name: str) -> pd.DataFrame:
    return pd.read_csv(DATA / f"{name}.csv")


def check_campaigns(df: pd.DataFrame, as_of: dt.date = AS_OF, rules: dict = RULES) -> pd.DataFrame:
    df = df.copy()
    end = pd.to_datetime(df["End_Date"]).dt.date
    flags = []
    for r, e in zip(df.itertuples(), end):
        f = []
        if r.Discount_Pct > rules["campaign_max_discount"]:
            f.append("discount")
        if r.Margin_Pct < rules["campaign_min_margin"]:
            f.append("margin")
        hours_past_end = (as_of - e).days * 24 - 24  # the end date runs to midnight
        if r.Status == "Live" and hours_past_end > rules["campaign_delist_hours"]:
            f.append("not_delisted")
        if str(r.Cancellation_Policy) != "Yes" or pd.isna(r.Start_Date) or pd.isna(r.End_Date):
            f.append("missing_field")
        flags.append(f)
    df["flag_codes"] = flags
    return df


def check_supply(df: pd.DataFrame, rules: dict = RULES) -> pd.DataFrame:
    df = df.copy()
    cat_median = df.groupby("Category")["Products"].transform("median")
    bookable_median = float(df["Bookable_Pct"].median())
    flags = []
    for r, med in zip(df.itertuples(), cat_median):
        f = []
        if r.Products < med * rules["supply_products_vs_median"]:
            f.append("few_products")
        if r.Bookable_Pct < bookable_median - rules["supply_bookable_gap"]:
            f.append("low_bookable")
        if r.Price_Index > rules["supply_max_price_index"]:
            f.append("high_price")
        flags.append(f)
    df["flag_codes"] = flags
    df.attrs["bookable_median"] = bookable_median
    return df


def check_requests(df: pd.DataFrame, as_of: dt.date = AS_OF, rules: dict = RULES) -> pd.DataFrame:
    df = df.copy()
    opened = pd.to_datetime(df["Opened"]).dt.date
    closed = pd.to_datetime(df["Closed"], errors="coerce").dt.date
    updated = pd.to_datetime(df["Last_Update"]).dt.date
    df["days"] = [((c if pd.notna(c) else as_of) - o).days for o, c in zip(opened, closed)]
    flags = []
    for r, u, days in zip(df.itertuples(), updated, df["days"]):
        f = []
        if r.Status != "Closed":
            if days > rules["request_due_days"]:
                f.append("overdue")
            if (as_of - u).days >= rules["request_stale_days"]:
                f.append("stale")
        flags.append(f)
    df["flag_codes"] = flags
    return df


def check_issues(df: pd.DataFrame, rules: dict = RULES) -> pd.DataFrame:
    df = df.copy()
    flags = []
    for r in df.itertuples():
        f = []
        if r.Severity >= rules["issue_high_severity"]:
            f.append("high_severity")
        if r.Status != "Closed" and (pd.isna(r.Owner) or not str(r.Owner).strip()):
            f.append("unassigned")
        flags.append(f)
    df["flag_codes"] = flags
    return df


def rank_product_queue(df: pd.DataFrame) -> pd.DataFrame:
    """Score = merchants affected x severity / effort; safety-related requests go first."""
    df = df.copy()
    df["score"] = (df["Merchants_Affected"] * df["Severity"] / df["Effort"].map(EFFORT_WEIGHT)).round(1)
    df["_safety"] = (df["Safety_Related"] == "Yes").astype(int)
    df = df.sort_values(["_safety", "score", "Merchants_Affected"], ascending=[False, False, False])
    df = df.drop(columns="_safety").reset_index(drop=True)
    df.insert(0, "rank", range(1, len(df) + 1))
    return df


def summary() -> dict:
    """Headline numbers for the BD tab, the weekly report and the deck."""
    c = check_campaigns(load("campaigns"))
    s = check_supply(load("supply_scorecard"))
    r = check_requests(load("requests"))
    i = check_issues(load("issues"))
    p = rank_product_queue(load("product_queue"))
    closed = r[r["Status"] == "Closed"]
    return {
        "campaigns": len(c), "campaigns_flagged": int(c["flag_codes"].map(bool).sum()),
        "supply_cells": len(s), "supply_cities": s["City"].nunique(), "supply_categories": s["Category"].nunique(),
        "supply_gaps": int(s["flag_codes"].map(bool).sum()), "bookable_median": s.attrs["bookable_median"],
        "requests": len(r), "requests_closed": len(closed), "requests_open": len(r) - len(closed),
        "requests_overdue": int(r["flag_codes"].map(lambda f: "overdue" in f).sum()),
        "avg_close_days": round(float(closed["days"].mean()), 1) if len(closed) else 0.0,
        "issues": len(i), "issues_high": int(i["flag_codes"].map(lambda f: "high_severity" in f).sum()),
        "issues_unassigned": int(i["flag_codes"].map(lambda f: "unassigned" in f).sum()),
        "top_issue_type": i["Issue_Type"].value_counts().index[0],
        "product_items": len(p), "product_top3": list(p["Request"].head(3)),
    }


if __name__ == "__main__":
    import json
    print(json.dumps(summary(), ensure_ascii=False, indent=2))
