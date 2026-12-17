"""Review Triage: classify negative theme park reviews, route them to teams and flag spikes."""
import os
import time
from pathlib import Path

import pandas as pd
import streamlit as st

import triage

HERE = Path(__file__).parent
st.set_page_config(page_title="Review Triage", layout="wide")

st.title("Review Triage")
st.caption(
    "Classifies negative traveler reviews by issue type, routes each to the responsible team "
    "and flags unusual spikes, so no one has to read every review by hand."
)

# ---------- Sidebar: settings ----------
with st.sidebar:
    st.header("1. Data")
    source = st.radio("Reviews", ["Sample data", "Upload CSV files"])
    uploads = []
    if source == "Upload CSV files":
        uploads = st.file_uploader(
            "Kaggle files (Disneyland Reviews, Reviews of Universal Studios) or any CSV with a review text column",
            type="csv", accept_multiple_files=True,
        )
    st.header("2. Filter")
    max_rating = st.slider("Keep reviews rated at or below", 1, 5, 2)
    max_rows = st.number_input("Maximum reviews to classify", 50, 50000, 2000, step=50)
    st.header("3. Classifier")
    has_key = bool(os.environ.get("ANTHROPIC_API_KEY"))
    options = ["Keyword rules"] + (["AI (Claude)"] if has_key else [])
    method = st.radio("Method", options)
    if not has_key:
        st.caption("AI classification turns on when ANTHROPIC_API_KEY is set on the server.")
    st.header("4. Spike alerts")
    freq = st.radio("Period", ["Month", "Week"], horizontal=True)
    window = st.slider("Compare with previous periods", 2, 12, 4)
    ratio = st.slider("Alert when count is above baseline ×", 1.1, 3.0, 1.5, step=0.1)
    min_count = st.number_input("Minimum count for an alert", 1, 100, 3)

# ---------- Load data ----------
frames = []
try:
    if source == "Sample data":
        raw = (HERE / "sample_reviews.csv").read_bytes()
        frames.append(triage.normalize(triage.read_csv_any(raw), "Sample"))
    else:
        for f in uploads or []:
            frames.append(triage.normalize(triage.read_csv_any(f.getvalue()), Path(f.name).stem))
except ValueError as e:
    st.error(str(e))

if not frames:
    st.info("Upload one or more CSV files in the sidebar, or switch to the sample data.")
    st.stop()

data = pd.concat(frames, ignore_index=True)
low = data[data["rating"].isna() | (data["rating"] <= max_rating)]
if len(low) > max_rows:
    low = low.sample(int(max_rows), random_state=42)
low = low.reset_index(drop=True)

if source == "Sample data":
    st.warning("Sample data: short illustrative reviews written for this demo, not real reviews.")

# ---------- Routing table ----------
st.subheader("Routing rules")
st.caption("Edit which team owns each issue type. Changes apply immediately.")
routing = st.data_editor(triage.DEFAULT_ROUTING, hide_index=True, width="stretch", disabled=["Issue type"])

# ---------- Classify ----------
@st.cache_data(show_spinner=False)
def run_rules(texts):
    return [triage.classify_rule(t) for t in texts]


@st.cache_data(show_spinner=False)
def run_ai(texts):
    return triage.classify_ai(list(texts))


start = time.perf_counter()
with st.spinner(f"Classifying {len(low):,} reviews…"):
    if method == "AI (Claude)":
        low["issue_type"] = run_ai(tuple(low["text"]))
        low["matched"] = ""
    else:
        res = run_rules(tuple(low["text"]))
        low["issue_type"] = [r[0] for r in res]
        low["matched"] = [r[1] for r in res]
elapsed = time.perf_counter() - start

result = triage.add_period(triage.route(low, routing), "M" if freq == "Month" else "W")

# ---------- Summary ----------
c1, c2, c3, c4 = st.columns(4)
c1.metric("Reviews loaded", f"{len(data):,}")
c2.metric(f"Rated {max_rating} or below, classified", f"{len(result):,}")
c3.metric("Time to classify", f"{elapsed:.1f} s")
c4.metric("Left for manual review", f"{(result['issue_type'] == 'Other').mean():.0%}")

# ---------- Report ----------
st.subheader("Issues by type")
by_type = result["issue_type"].value_counts().reindex(triage.CATEGORIES, fill_value=0)
st.bar_chart(by_type)

left, right = st.columns(2)
with left:
    st.markdown("**Issue type × park (share of each park's reviews)**")
    pivot = pd.crosstab(result["issue_type"], result["park"], normalize="columns").reindex(triage.CATEGORIES, fill_value=0)
    st.dataframe(pivot.style.format("{:.0%}"), width="stretch")
with right:
    st.markdown("**Workload by team**")
    st.dataframe(result["team"].value_counts().rename("Reviews"), width="stretch")

st.subheader(f"Trend by {freq.lower()}")
dated = result[result["period"] != "No date"]
if dated.empty:
    st.caption("No dates found in the data, so trends and spike alerts are not available.")
else:
    trend = dated.groupby(["period", "issue_type"]).size().unstack(fill_value=0).sort_index()
    st.line_chart(trend)

st.subheader("Spike alerts")
spikes = triage.detect_spikes(result, window=window, ratio=ratio, min_count=int(min_count))
if spikes.empty:
    st.success("No spikes with the current settings.")
else:
    st.error(f"{len(spikes)} spike(s): an issue type rose above {ratio}× its average of the previous {window} periods.")
    st.dataframe(spikes, hide_index=True, width="stretch")

# ---------- Accuracy check ----------
st.subheader("Accuracy check")
st.caption("Upload a CSV of reviews you labeled by hand (columns: id, label) to see how often the classifier agrees.")
label_file = st.file_uploader("Manual labels", type="csv", key="labels")
if label_file is None and source == "Sample data":
    label_file_bytes = (HERE / "sample_labels.csv").read_bytes()
    st.caption("Showing the sample labels.")
else:
    label_file_bytes = label_file.getvalue() if label_file else None
if label_file_bytes:
    acc, n, confusion = triage.accuracy(result, triage.read_csv_any(label_file_bytes))
    if n:
        st.metric("Agreement with manual labels", f"{acc:.0%}", help=f"Based on {n} labeled reviews")
        st.dataframe(confusion, width="stretch")
    else:
        st.warning("No review ids in the labels file match the classified reviews.")

# ---------- Detail and export ----------
st.subheader("Classified reviews")
cols = ["id", "park", "date", "rating", "issue_type", "team", "matched", "text"]
st.dataframe(result[cols], hide_index=True, width="stretch")
st.download_button("Download classified reviews (CSV)", result[cols].to_csv(index=False).encode("utf-8"),
                   "classified_reviews.csv", "text/csv")
