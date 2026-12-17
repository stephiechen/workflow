"""Review Triage: classify negative traveler reviews, route them to teams, flag spikes
and score merchant health, with a playbook action for each flagged merchant."""
import os
import time
from pathlib import Path

import pandas as pd
import streamlit as st

import playbooks
import triage

HERE = Path(__file__).parent
st.set_page_config(page_title="Review Triage", layout="wide")

st.title("Review Triage")
st.caption(
    "Classifies negative traveler reviews by issue type, routes each to the responsible team, "
    "flags spikes and scores each merchant, so the team knows which merchants to act on first "
    "without reading every review by hand."
)

SAMPLE_EXP = "Sample: experiences"
SAMPLE_PARKS = "Sample: theme parks"
UPLOAD = "Upload CSV files"

# ---------- Sidebar: settings ----------
with st.sidebar:
    st.header("1. Data")
    source = st.radio("Reviews", [SAMPLE_EXP, SAMPLE_PARKS, UPLOAD])
    uploads, merchant_upload = [], None
    if source == UPLOAD:
        uploads = st.file_uploader(
            "Review files: any CSV with a review text column (e.g. the Kaggle Disneyland or Universal files)",
            type="csv", accept_multiple_files=True,
        )
        merchant_upload = st.file_uploader(
            "Optional: merchant bookings (columns Merchant, Monthly_Bookings)", type="csv", key="merchants")
    default_tax = 1 if source == SAMPLE_PARKS else 0
    tax_name = st.selectbox("Issue types", list(triage.TAXONOMIES), index=default_tax,
                            help="Experiences: tours, water and outdoor activities, cultural experiences, spas.")
    tax = triage.TAXONOMIES[tax_name]

    st.header("2. Filter")
    max_rating = st.slider("Keep reviews rated at or below", 1, 5, 2)
    max_rows = st.number_input("Maximum reviews to classify", 50, 50000, 2000, step=50)

    st.header("3. Classifier")
    has_key = bool(os.environ.get("ANTHROPIC_API_KEY"))
    method = st.radio("Method", ["Keyword rules"] + (["AI (Claude)"] if has_key else []))
    if not has_key:
        st.caption("AI classification turns on when ANTHROPIC_API_KEY is set on the server.")

    st.header("4. Spike alerts")
    freq = st.radio("Period", ["Month", "Week"], horizontal=True)
    window = st.slider("Compare with previous periods", 2, 12, 3)
    ratio = st.slider("Alert when count is above baseline ×", 1.1, 3.0, 1.5, step=0.1)
    min_count = st.number_input("Minimum count for an alert", 1, 100, 3)

    st.header("5. Merchant health")
    intervene_index = st.slider("Intervene at ≥ × median merchant score", 1.5, 10.0, 3.0, step=0.1)
    watch_index = st.slider("Watch at ≥ × median merchant score", 1.1, 5.0, 1.7, step=0.1)
    trend_ratio = st.slider("Rising when latest period is ≥ × earlier average", 1.2, 5.0, 2.0, step=0.1)

    st.header("6. Time saved")
    minutes_per_review = st.number_input("Minutes to read and route one review by hand", 0.1, 10.0, 1.0, step=0.1)

# ---------- Load data ----------
frames, merchants = [], None
try:
    if source == SAMPLE_EXP:
        frames.append(triage.normalize(triage.read_csv_any((HERE / "sample_experiences.csv").read_bytes()), "Sample"))
        merchants = pd.read_csv(HERE / "merchants.csv")
    elif source == SAMPLE_PARKS:
        frames.append(triage.normalize(triage.read_csv_any((HERE / "sample_reviews.csv").read_bytes()), "Sample"))
    else:
        for f in uploads or []:
            frames.append(triage.normalize(triage.read_csv_any(f.getvalue()), Path(f.name).stem))
        if merchant_upload is not None:
            merchants = triage.read_csv_any(merchant_upload.getvalue())
except ValueError as e:
    st.error(str(e))

if not frames:
    st.info("Upload one or more CSV files in the sidebar, or switch to sample data.")
    st.stop()

data = pd.concat(frames, ignore_index=True)
low = data[data["rating"].isna() | (data["rating"] <= max_rating)]
if len(low) > max_rows:
    low = low.sample(int(max_rows), random_state=42)
low = low.reset_index(drop=True)

if source != UPLOAD:
    st.warning("Sample data: invented merchants and reviews written for this demo, not real reviews.")

# ---------- Routing table ----------
with st.expander("Routing rules and severity", expanded=False):
    st.caption("Edit which team owns each issue type, and how much it weighs in the merchant health score (1–5).")
    routing = st.data_editor(triage.default_routing(tax), hide_index=True, width="stretch",
                             disabled=["Issue type"], key=f"routing-{tax.name}")


# ---------- Classify ----------
@st.cache_data(show_spinner=False)
def run_rules(texts, tax_key):
    t = triage.TAXONOMIES[tax_key]
    return [triage.classify_rule(x, t) for x in texts]


@st.cache_data(show_spinner=False)
def run_ai(texts, tax_key):
    return triage.classify_ai(list(texts), triage.TAXONOMIES[tax_key])


start = time.perf_counter()
with st.spinner(f"Classifying {len(low):,} reviews…"):
    if method == "AI (Claude)":
        low["issue_type"] = run_ai(tuple(low["text"]), tax.name)
        low["matched"] = ""
    else:
        res = run_rules(tuple(low["text"]), tax.name)
        low["issue_type"] = [r[0] for r in res]
        low["matched"] = [r[1] for r in res]
elapsed = time.perf_counter() - start

result = triage.add_period(triage.route(low, routing), "M" if freq == "Month" else "W")
health = triage.merchant_health(result, data, merchants, intervene_index=intervene_index,
                                watch_index=watch_index, trend_ratio=trend_ratio)

# ---------- Summary ----------
manual_share = (result["issue_type"] == "Other").mean() if len(result) else 0
hours_saved = len(result) * (1 - manual_share) * minutes_per_review / 60
n_intervene = int((health["status"] == "Intervene").sum()) if not health.empty else 0
n_watch = int((health["status"] == "Watch").sum()) if not health.empty else 0

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Reviews loaded", f"{len(data):,}")
c2.metric(f"Rated {max_rating} or below", f"{len(result):,}", help=f"Classified in {elapsed:.1f} s")
c3.metric("Left for manual review", f"{manual_share:.0%}")
c4.metric("Merchants to act on", f"{n_intervene}", help=f"Intervene: {n_intervene} · Watch: {n_watch}")
c5.metric("Reading time saved", f"{hours_saved:.1f} h",
          help=f"Reviews routed automatically × {minutes_per_review} min each. An estimate; edit the minutes in the sidebar.")

tab_merchants, tab_issues, tab_quality, tab_detail = st.tabs(
    ["Merchant health", "Issues & trends", "Accuracy check", "Classified reviews"])

# ---------- Merchant health ----------
with tab_merchants:
    if health.empty:
        st.info("No negative reviews to score.")
    else:
        basis = health.attrs.get("basis", "reviews")
        score_col = f"score_per_100_{basis}"
        st.markdown(
            f"**Score** = severity-weighted negative reviews per 100 {basis}"
            + ("" if basis == "bookings" else " (upload merchant bookings to score per 100 bookings)")
            + f"; **index** = score ÷ the median merchant's score ({health.attrs['median']:.2f}). "
              f"**Intervene**: any safety report in the last 2 periods, index ≥ {intervene_index}, "
              f"or rising ≥ {trend_ratio}× while index ≥ {watch_index}. **Watch**: index ≥ {watch_index}, "
              f"or rising from a low base."
        )
        colors = {"Intervene": "background-color: #f8d7da", "Watch": "background-color: #fff3cd", "Normal": ""}
        show = health[["status", "merchant", "activity", "location", "negative_reviews", score_col,
                       "index", "latest_period", "prev_avg", "top_issue", "top_issue_share", "owner", "why"]]
        st.dataframe(
            show.style.map(lambda v: colors.get(v, ""), subset=["status"])
                .format({score_col: "{:.2f}", "index": "{:.1f}×", "prev_avg": "{:.1f}", "top_issue_share": "{:.0%}"}),
            hide_index=True, width="stretch",
        )

        st.subheader("Action tickets")
        flagged = health[health["status"] != "Normal"]
        if flagged.empty:
            st.success("No merchants flagged with the current settings.")
        else:
            st.caption("One ticket per flagged merchant: what to do, who owns it, example reviews and a "
                       "draft message to the merchant from the playbook (playbooks.py).")
            choice = st.selectbox("Merchant", flagged["merchant"],
                                  format_func=lambda m: f"{m} ({flagged.set_index('merchant').loc[m, 'status']})")
            row = flagged.set_index("merchant").loc[choice].copy()
            row["merchant"] = choice
            left, right = st.columns([2, 3])
            with left:
                g = result[(result["merchant"] == choice) & (result["period"] != "No date")]
                st.markdown("**Negative reviews by period**")
                st.bar_chart(g.groupby(["period", "issue_type"]).size().unstack(fill_value=0))
            with right:
                st.markdown(playbooks.ticket(row, result))
            all_tickets = "\n\n---\n\n".join(
                playbooks.ticket(r, result) for _, r in flagged.iterrows())
            st.download_button("Download all tickets (Markdown)", all_tickets.encode("utf-8"),
                               "merchant_action_tickets.md", "text/markdown")

# ---------- Issues and trends ----------
with tab_issues:
    st.subheader("Issues by type")
    st.bar_chart(result["issue_type"].value_counts().reindex(tax.categories, fill_value=0))

    left, right = st.columns(2)
    with left:
        group_col = "category" if result["category"].str.len().gt(0).any() else "location"
        st.markdown(f"**Issue type × {group_col} (share of each column's reviews)**")
        pivot = pd.crosstab(result["issue_type"], result[group_col], normalize="columns").reindex(tax.categories, fill_value=0)
        st.dataframe(pivot.style.format("{:.0%}"), width="stretch")
    with right:
        st.markdown("**Workload by team**")
        st.dataframe(result["team"].value_counts().rename("Reviews"), width="stretch")

    st.subheader(f"Trend by {freq.lower()}")
    dated = result[result["period"] != "No date"]
    if dated.empty:
        st.caption("No dates found in the data, so trends and spike alerts are not available.")
    else:
        st.line_chart(dated.groupby(["period", "issue_type"]).size().unstack(fill_value=0).sort_index())

    st.subheader("Spike alerts")
    spikes = triage.detect_spikes(result, window=window, ratio=ratio, min_count=int(min_count))
    if spikes.empty:
        st.success("No spikes with the current settings.")
    else:
        st.error(f"{len(spikes)} spike(s): an issue type rose above {ratio}× its average of the previous {window} periods.")
        st.dataframe(spikes, hide_index=True, width="stretch")

# ---------- Accuracy check ----------
with tab_quality:
    st.caption("Upload a CSV of reviews you labeled by hand (columns: id, label) to see how often the classifier agrees.")
    label_file = st.file_uploader("Manual labels", type="csv", key="labels")
    sample_labels = {SAMPLE_EXP: "sample_experiences_labels.csv", SAMPLE_PARKS: "sample_labels.csv"}.get(source)
    if label_file is not None:
        label_bytes = label_file.getvalue()
    elif sample_labels:
        label_bytes = (HERE / sample_labels).read_bytes()
        st.caption("Showing the sample labels (the issue type each sample review was written for).")
    else:
        label_bytes = None
    if label_bytes:
        acc, n, confusion = triage.accuracy(result, triage.read_csv_any(label_bytes))
        if n:
            st.metric("Agreement with labels", f"{acc:.0%}", help=f"Based on {n} labeled reviews")
            st.caption("Rows: label. Columns: what the classifier chose. Off-diagonal cells are mistakes; "
                       "the 'Other' column is reviews left for a person to read.")
            st.dataframe(confusion, width="stretch")
        else:
            st.warning("No review ids in the labels file match the classified reviews.")

# ---------- Detail and export ----------
with tab_detail:
    cols = ["id", "merchant", "activity", "location", "date", "rating", "issue_type", "severity", "team", "matched", "text"]
    st.dataframe(result[cols], hide_index=True, width="stretch")
    st.download_button("Download classified reviews (CSV)", result[cols].to_csv(index=False).encode("utf-8"),
                       "classified_reviews.csv", "text/csv")
