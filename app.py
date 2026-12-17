"""Review Triage: classify negative traveler reviews, route them to teams, flag spikes
and score merchant health, with a playbook action for each flagged merchant."""
import html
import os
import time
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

import bd_view
import playbooks
import triage
from ui_text import COLUMNS_ZH, issue, secs, status, t, why

HERE = Path(__file__).parent
REPO_URL = "https://github.com/stephiechen/workflow"
st.set_page_config(page_title="Review Triage", page_icon="🧭", layout="wide", initial_sidebar_state="collapsed")

# Chart colors: validated categorical slots (see the dataviz reference palette) and status colors.
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600"]
GRAY = "#b4b4b0"
INK, INK_2 = "#191919", "#666666"
STATUS_COLOR = {"Intervene": "#dc3c3d", "Watch": "#fbb315", "Normal": "#0aac23"}
STATUS_TEXT = {"Intervene": "#c42e2f", "Watch": "#a87400", "Normal": "#1f7a2e"}

st.markdown(
    f"""
<style>
.block-container {{padding-top: 2.2rem; max-width: 1200px;}}
h1 {{font-weight: 750; letter-spacing: -0.02em;}}
.subtitle {{color: {INK_2}; font-size: 1.05rem; margin: -0.6rem 0 1.2rem;}}
.hero {{background: #ffffff; border: 1px solid #e4e4df; border-radius: 14px; padding: 1.1rem 1.3rem;
        font-size: 1.12rem; line-height: 1.6; margin-bottom: 0.4rem;}}
.note {{color: {INK_2}; font-size: 0.85rem; margin: 0.2rem 0 1.2rem;}}
.card {{background: #ffffff; border: 1px solid #e4e4df; border-left: 5px solid var(--c); border-radius: 12px;
        padding: 0.9rem 1rem 0.7rem; min-height: 190px;}}
.pill {{display: inline-block; font-size: 0.78rem; font-weight: 650; padding: 0.12rem 0.55rem; border-radius: 999px;
        background: var(--bg); color: {INK};}}
.card h4 {{margin: 0.45rem 0 0.1rem; font-size: 1.12rem; padding: 0;}}
.card .sub {{color: {INK_2}; font-size: 0.88rem; margin-bottom: 0.5rem;}}
.card .why {{font-size: 0.9rem; margin-bottom: 0.55rem;}}
.card .meta {{font-size: 0.83rem; color: {INK_2};}}
.card .meta b {{color: {INK}; font-weight: 600;}}
div[data-testid="stMetric"] {{background: #ffffff; border: 1px solid #e4e4df; border-radius: 12px; padding: 0.7rem 0.9rem;}}
.footer {{color: {INK_2}; font-size: 0.85rem; margin-top: 2rem;}}
</style>
""",
    unsafe_allow_html=True,
)

# ---------- Language ----------
head_l, head_r = st.columns([6, 1], vertical_alignment="center")
with head_r:
    lang_label = st.segmented_control("Language", ["中文", "EN"], default="中文", label_visibility="collapsed")
lang = "en" if lang_label == "EN" else "zh"
with head_l:
    st.title(t("title", lang))
st.markdown(f'<div class="subtitle">{t("subtitle", lang)}</div>', unsafe_allow_html=True)

# ---------- Sidebar: settings ----------
SRC = {"exp": t("src_exp", lang), "parks": t("src_parks", lang), "upload": t("src_upload", lang)}
with st.sidebar:
    st.header(t("sb_data", lang))
    src_key = st.radio(t("sb_reviews", lang), list(SRC), format_func=SRC.get, key="source")
    uploads, merchant_upload = [], None
    if src_key == "upload":
        uploads = st.file_uploader(t("sb_upload", lang), type="csv", accept_multiple_files=True)
        merchant_upload = st.file_uploader(t("sb_merchants", lang), type="csv", key="merchants")
    # Sample data comes with its own issue types; only uploaded files let you choose.
    if src_key == "upload":
        tax_name = st.selectbox(t("sb_types", lang), list(triage.TAXONOMIES), help=t("sb_types_help", lang))
    else:
        tax_name = "Theme parks" if src_key == "parks" else "Experiences"
        st.caption(t("sb_types_fixed", lang, name=t("tax_" + ("parks" if src_key == "parks" else "exp"), lang)))
    tax = triage.TAXONOMIES[tax_name]

    st.header(t("sb_filter", lang))
    max_rating = st.slider(t("sb_rating", lang), 1, 5, 2)
    max_rows = st.number_input(t("sb_max", lang), 50, 50000, 2000, step=50)

    st.header(t("sb_classifier", lang))
    has_key = bool(os.environ.get("ANTHROPIC_API_KEY"))
    use_ai = st.radio(t("sb_classifier", lang), [False] + ([True] if has_key else []),
                      format_func=lambda v: "AI (Claude)" if v else t("sb_rules", lang), label_visibility="collapsed")
    if not has_key:
        st.caption(t("sb_ai_note", lang))

    st.header(t("sb_spikes", lang))
    freq = st.radio(t("sb_period", lang), ["M", "W"], horizontal=True,
                    format_func=lambda v: t("sb_month" if v == "M" else "sb_week", lang))
    window = st.slider(t("sb_window", lang), 2, 12, 3)
    ratio = st.slider(t("sb_ratio", lang), 1.1, 3.0, 1.5, step=0.1)
    min_count = st.number_input(t("sb_min", lang), 1, 100, 3)

    st.header(t("sb_health", lang))
    intervene_index = st.slider(t("sb_ii", lang), 1.5, 10.0, 3.0, step=0.1)
    watch_index = st.slider(t("sb_wi", lang), 1.1, 5.0, 1.7, step=0.1)
    trend_ratio = st.slider(t("sb_tr", lang), 1.2, 5.0, 2.0, step=0.1)

    st.header(t("sb_time", lang))
    minutes_per_review = st.number_input(t("sb_minutes", lang), 0.1, 10.0, 1.0, step=0.1)

# ---------- Load data ----------
frames, merchants = [], None
try:
    if src_key == "exp":
        frames.append(triage.normalize(triage.read_csv_any((HERE / "sample_experiences.csv").read_bytes()), "Sample"))
        merchants = pd.read_csv(HERE / "merchants.csv")
    elif src_key == "parks":
        frames.append(triage.normalize(triage.read_csv_any((HERE / "sample_reviews.csv").read_bytes()), "Sample"))
    else:
        for f in uploads or []:
            frames.append(triage.normalize(triage.read_csv_any(f.getvalue()), Path(f.name).stem))
        if merchant_upload is not None:
            merchants = triage.read_csv_any(merchant_upload.getvalue())
except ValueError as e:
    st.error(str(e))

if not frames:
    st.info(t("upload_prompt", lang))
    st.stop()

data = pd.concat(frames, ignore_index=True)
low = data[data["rating"].isna() | (data["rating"] <= max_rating)]
if len(low) > max_rows:
    low = low.sample(int(max_rows), random_state=42)
low = low.reset_index(drop=True)

# ---------- Routing (edited in the Settings tab; read here so edits apply to the whole page) ----------
ROUTING_KEY = f"routing-{tax.name}"


def current_routing() -> pd.DataFrame:
    df = triage.default_routing(tax)
    edits = st.session_state.get(ROUTING_KEY, {}).get("edited_rows", {})
    for i, change in edits.items():
        for col, val in change.items():
            df.at[int(i), col] = val
    return df


routing = current_routing()


# ---------- Classify ----------
@st.cache_data(show_spinner=False)
def run_rules(texts, tax_key):
    tx = triage.TAXONOMIES[tax_key]
    return [triage.classify_rule(x, tx) for x in texts]


@st.cache_data(show_spinner=False)
def run_ai(texts, tax_key):
    return triage.classify_ai(list(texts), triage.TAXONOMIES[tax_key])


start = time.perf_counter()
with st.spinner("…"):
    if use_ai:
        low["issue_type"] = run_ai(tuple(low["text"]), tax.name)
        low["matched"] = ""
    else:
        res = run_rules(tuple(low["text"]), tax.name)
        low["issue_type"] = [r[0] for r in res]
        low["matched"] = [r[1] for r in res]
elapsed = time.perf_counter() - start

result = triage.add_period(triage.route(low, routing), freq)
health = triage.merchant_health(result, data, merchants, intervene_index=intervene_index,
                                watch_index=watch_index, trend_ratio=trend_ratio)
spikes = triage.detect_spikes(result, window=window, ratio=ratio, min_count=int(min_count))

periods = sorted(p for p in result["period"].unique() if p != "No date")
latest = periods[-1] if periods else "—"
manual_share = (result["issue_type"] == "Other").mean() if len(result) else 0
flagged = health[health["status"] != "Normal"] if not health.empty else health
n_int = int((health["status"] == "Intervene").sum()) if not health.empty else 0
n_watch = len(flagged) - n_int

# ---------- Hero ----------
hero_key = "hero" if len(flagged) else "hero_none"
st.markdown(f'<div class="hero">{t(hero_key, lang, latest=latest, n_int=n_int, n_watch=n_watch, n_neg=len(result), secs=secs(elapsed, lang), auto=1 - manual_share)}</div>',
            unsafe_allow_html=True)
if src_key != "upload":
    st.markdown(f'<div class="note">{t("sample_note", lang)}</div>', unsafe_allow_html=True)

c1, c2, c3, c4 = st.columns(4)
c1.metric(t("m_reviews", lang), f"{len(data):,}")
c2.metric(t("m_neg", lang), f"{len(result):,}")
c3.metric(t("m_manual", lang), f"{manual_share:.0%}")
c4.metric(t("m_saved", lang), f"{len(result) * (1 - manual_share) * minutes_per_review / 60:.1f} h",
          help=t("m_saved_help", lang, m=minutes_per_review))

# ---------- Merchant cards ----------
st.subheader(t("act_header", lang))
if flagged.empty:
    st.success(t("act_none", lang))
else:
    per_row = 2
    colon = "：" if lang == "zh" else ": "
    for i in range(0, len(flagged), per_row):
        cols = st.columns(per_row)
        for col, (_, r) in zip(cols, flagged.iloc[i:i + per_row].iterrows()):
            c = STATUS_COLOR[r["status"]]
            where = " · ".join(x for x in (r["activity"], r["location"]) if x and x != r["merchant"])
            with col:
                st.markdown(
                    f"""<div class="card" style="--c:{c}; --bg:{c}33">
<span class="pill">{status(r['status'], lang)}</span>
<h4>{html.escape(r['merchant'])}</h4>
<div class="sub">{html.escape(where)}</div>
<div class="why">{html.escape(why(r['why'], lang))}</div>
<div class="meta">{t('top_issue', lang)}{colon}<b>{html.escape(issue(r['top_issue'], lang))}</b> &nbsp;·&nbsp;
{t('owner', lang)}{colon}<b>{html.escape(r['owner'])}</b></div>
</div>""",
                    unsafe_allow_html=True,
                )
                with st.expander(t("open_ticket", lang)):
                    st.markdown(playbooks.ticket(r, result, level=5, title=False, summary=False))
    all_tickets = "\n\n---\n\n".join(playbooks.ticket(r, result) for _, r in flagged.iterrows())
    st.download_button(t("download_tickets", lang), all_tickets.encode("utf-8"), "merchant_action_tickets.md",
                       "text/markdown")


# ---------- Chart helpers ----------
def style(chart, height: int):
    return (chart.properties(height=height, background="#ffffff",
                             padding={"left": 12, "right": 12, "top": 12, "bottom": 12})
            .configure_view(stroke=None)
            .configure_axis(labelColor=INK_2, titleColor=INK_2, gridColor="#ececea", domainColor="#d6d6d2",
                            tickColor="#d6d6d2", labelFontSize=12, titleFontSize=12, labelLimit=260)
            .configure_legend(labelColor=INK, titleColor=INK_2, orient="top", labelFontSize=12))


def shade(df: pd.DataFrame):
    """Light-to-dark blue cell background by value (one hue, no matplotlib needed)."""
    vmax = float(df.to_numpy().max()) or 1.0

    def cell(v):
        a = 0.08 + 0.72 * (float(v) / vmax)
        return f"background-color: rgba(37,125,224,{a:.2f}); color: {'#ffffff' if a > 0.55 else INK}"
    return df.map(cell)


def fold_issues(df: pd.DataFrame, keep: list[str]) -> pd.Series:
    return df["issue_type"].where(df["issue_type"].isin(keep), "Other")


tab_h, tab_bd, tab_i, tab_q, tab_d, tab_s = st.tabs(
    [t("tab_health", lang), t("tab_bd", lang), t("tab_issues", lang), t("tab_quality", lang), t("tab_detail", lang),
     t("tab_settings", lang)])

# ---------- BD operations ----------
with tab_bd:
    bd_view.render(lang)

# ---------- Merchant health ----------
with tab_h:
    if health.empty:
        st.info(t("act_none", lang))
    else:
        basis = health.attrs.get("basis", "reviews")
        st.markdown(t("health_explain", lang, basis=t(f"basis_{basis}", lang), ii=intervene_index,
                      wi=watch_index, tr=trend_ratio))
        score_col = f"score_per_100_{basis}"
        show = health[["status", "merchant", "activity", "location", "negative_reviews", score_col, "index",
                       "latest_period", "prev_avg", "top_issue", "owner", "why"]].copy()
        raw_status = list(show["status"])
        show["status"] = show["status"].map(lambda s: status(s, lang))
        show["top_issue"] = show["top_issue"].map(lambda s: issue(s, lang))
        show["why"] = show["why"].map(lambda s: why(s, lang))
        if lang == "zh":
            show = show.rename(columns=COLUMNS_ZH)
        cols = list(show.columns)
        st.dataframe(
            show.style.apply(lambda col: [f"color: {STATUS_TEXT[s]}; font-weight: 600" for s in raw_status],
                             subset=[cols[0]])
                .format({cols[5]: "{:.2f}", cols[6]: "{:.1f}×", cols[8]: "{:.1f}"}),
            hide_index=True, width="stretch", height=min(36 * (len(show) + 1) + 4, 520),
        )

        st.markdown(f"**{t('merchant_trend', lang)}**")
        status_of = health.set_index("merchant")["status"]
        choice = st.selectbox(t("pick_merchant", lang), health["merchant"],
                              format_func=lambda m: f"{m} · {status(status_of[m], lang, icon=False)}")
        g = result[(result["merchant"] == choice) & (result["period"] != "No date")].copy()
        if not g.empty:
            other = "其他／較小的議題" if lang == "zh" else "Other / smaller issues"
            keep = [k for k in g["issue_type"].value_counts().index if k != "Other"][:3]
            g["Issue"] = fold_issues(g, keep).map(lambda s: other if s == "Other" else issue(s, lang))
            order = [issue(k, lang) for k in keep] + [other]
            counts = g.groupby(["period", "Issue"]).size().reset_index(name="n")
            counts["stack"] = counts["Issue"].map({k: i for i, k in enumerate(order)})
            chart = alt.Chart(counts).mark_bar(stroke="#ffffff", strokeWidth=2).encode(
                x=alt.X("period:N", title=None, sort=periods, axis=alt.Axis(labelAngle=0)),
                y=alt.Y("n:Q", title=None, axis=alt.Axis(tickMinStep=1)),
                color=alt.Color("Issue:N", sort=order, title=None,
                                scale=alt.Scale(domain=order, range=SERIES[:len(keep)] + [GRAY])),
                order=alt.Order("stack:Q"),
                tooltip=[alt.Tooltip("period:N", title="Period"), alt.Tooltip("Issue:N"),
                         alt.Tooltip("n:Q", title="Reviews")],
            )
            st.altair_chart(style(chart, 260), width="stretch")

# ---------- Issues and trends ----------
with tab_i:
    left, right = st.columns(2)
    for col, title, series in (
        (left, t("issues_by_type", lang), result["issue_type"].map(lambda s: issue(s, lang))),
        (right, t("workload", lang), result["team"]),
    ):
        with col:
            st.markdown(f"**{title}**")
            df = series.value_counts().rename_axis("label").reset_index(name="n")
            base = alt.Chart(df).encode(y=alt.Y("label:N", sort="-x", title=None),
                                        x=alt.X("n:Q", title=None, axis=alt.Axis(tickMinStep=1)))
            bars = base.mark_bar(color=SERIES[0], cornerRadiusEnd=4, height=16).encode(
                tooltip=[alt.Tooltip("label:N", title=" "), alt.Tooltip("n:Q", title="Reviews")])
            labels = base.mark_text(align="left", dx=4, color=INK_2, fontSize=11).encode(text="n:Q")
            st.altair_chart(style(bars + labels, 30 * len(df) + 20), width="stretch")

    st.markdown(f"**{t('trend', lang)}**")
    dated = result[result["period"] != "No date"].copy()
    if dated.empty:
        st.caption(t("no_dates", lang))
    else:
        # Up to 4 lines: issue types with spikes first (largest jump first), then the most frequent.
        spiked = [] if spikes.empty else list(
            spikes[spikes["issue_type"] != "Other"].sort_values("ratio", ascending=False)["issue_type"].drop_duplicates())
        frequent = [k for k in dated["issue_type"].value_counts().index if k != "Other"]
        keep = list(dict.fromkeys(spiked + frequent))[:4]
        dated = dated[dated["issue_type"].isin(keep)]
        dated["Issue"] = dated["issue_type"].map(lambda s: issue(s, lang))
        order = [issue(k, lang) for k in keep]
        trend = (dated.groupby(["period", "Issue"]).size().unstack(fill_value=0)
                 .reindex(periods, fill_value=0).stack().reset_index(name="n"))
        x = alt.X("period:N", title=None, sort=periods, axis=alt.Axis(labelAngle=0))
        lines = alt.Chart(trend).mark_line(strokeWidth=2, point=alt.OverlayMarkDef(size=70, filled=True)).encode(
            x=x, y=alt.Y("n:Q", title=None, axis=alt.Axis(tickMinStep=1)),
            color=alt.Color("Issue:N", sort=order, title=None, scale=alt.Scale(domain=order, range=SERIES[:len(keep)])),
            tooltip=[alt.Tooltip("period:N", title="Period"), alt.Tooltip("Issue:N"), alt.Tooltip("n:Q", title="Reviews")],
        )
        layers = lines
        sp = spikes[spikes["issue_type"].isin(keep)].copy() if not spikes.empty else spikes
        if not sp.empty:
            sp["Issue"] = sp["issue_type"].map(lambda s: issue(s, lang))
            rings = alt.Chart(sp).mark_point(size=360, strokeWidth=2.5, filled=False, color=INK).encode(
                x=x, y="count:Q",
                tooltip=[alt.Tooltip("Issue:N"), alt.Tooltip("period:N", title="Period"),
                         alt.Tooltip("count:Q", title="Reviews"), alt.Tooltip("ratio:Q", title="× baseline")])
            layers = lines + rings
        st.altair_chart(style(layers, 300), width="stretch")
        st.caption(t("trend_note", lang, r=ratio, w=window))

    group_col = "category" if result["category"].str.len().gt(0).any() else "location"
    gname = {"category": {"en": "category", "zh": "品類"}, "location": {"en": "location", "zh": "地點"}}[group_col][lang]
    st.markdown(f"**{t('by_group', lang, g=gname)}**")
    pivot = pd.crosstab(result["issue_type"], result[group_col], normalize="columns").reindex(tax.categories, fill_value=0)
    pivot.index = [issue(i, lang) for i in pivot.index]
    st.dataframe(pivot.style.format("{:.0%}").apply(shade, axis=None), width="stretch")

    st.markdown(f"**{t('spikes', lang)}**")
    if spikes.empty:
        st.success(t("no_spikes", lang))
    else:
        sp = spikes.copy()
        sp["issue_type"] = sp["issue_type"].map(lambda s: issue(s, lang))
        st.dataframe(sp, hide_index=True, width="stretch")

# ---------- Accuracy check ----------
with tab_q:
    st.caption(t("acc_caption", lang))
    label_file = st.file_uploader(t("acc_upload", lang), type="csv", key="labels")
    sample_labels = {"exp": "sample_experiences_labels.csv", "parks": "sample_labels.csv"}.get(src_key)
    if label_file is not None:
        label_bytes = label_file.getvalue()
    elif sample_labels:
        label_bytes = (HERE / sample_labels).read_bytes()
    else:
        label_bytes = None
    if label_bytes:
        acc, n, confusion = triage.accuracy(result, triage.read_csv_any(label_bytes))
        if n:
            st.metric(t("acc_metric", lang), f"{acc:.0%}", help=f"n = {n}")
            st.caption(t("acc_confusion", lang))
            st.dataframe(confusion.style.apply(shade, axis=None), width="stretch")
        else:
            st.warning(t("acc_nomatch", lang))

# ---------- Detail and export ----------
with tab_d:
    cols = ["id", "merchant", "activity", "location", "date", "rating", "issue_type", "severity", "team", "matched", "text"]
    st.dataframe(result[cols], hide_index=True, width="stretch")
    st.download_button(t("download_reviews", lang), result[cols].to_csv(index=False).encode("utf-8"),
                       "classified_reviews.csv", "text/csv")

# ---------- Settings and method ----------
with tab_s:
    st.markdown(f"**{t('routing_title', lang)}**")
    st.caption(t("routing_caption", lang))
    st.data_editor(triage.default_routing(tax), hide_index=True, width="stretch", disabled=["Issue type"],
                   key=ROUTING_KEY,
                   column_config={"Severity": st.column_config.NumberColumn(min_value=1, max_value=5, step=1)})
    st.markdown(f"**{t('method_title', lang)}**")
    st.markdown(t("method", lang))

st.markdown(f'<div class="footer"><a href="{REPO_URL}" target="_blank">{t("source_link", lang)}</a></div>',
            unsafe_allow_html=True)
