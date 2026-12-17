"""The BD operations tab: campaign checks, supply scorecard, request tracking,
issue log and product queue, each with its rules and the rows that break them."""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

import bd
from ui_text import ISSUE_ZH

ACCENT, INK, INK_2 = "#257de0", "#191919", "#666666"
FLAG_BG = "background-color: #fbe3e2"

TXT = {
    "intro": {
        "en": "Demo data as of Monday {d}, for the same 25 invented merchants as the review tabs. Rows that break a rule are highlighted.",
        "zh": "示範資料，以 {d}（週一）為基準，商家與評論分頁相同，都是 25 家虛構商家。違反規則的列會標出顏色。",
    },
    "t_camp": {"en": "Campaign checks", "zh": "促銷活動檢查"},
    "t_supply": {"en": "Supply scorecard", "zh": "供給評分卡"},
    "t_req": {"en": "Request tracking", "zh": "請求追蹤"},
    "t_issue": {"en": "Issue log", "zh": "問題紀錄"},
    "t_prod": {"en": "Product queue", "zh": "產品需求排序"},
    "h_camp": {"en": "{n} campaigns, {k} break a rule and go back to BD before going live",
               "zh": "{n} 檔促銷中 {k} 檔違規，上架前就退回 BD 修正"},
    "h_supply": {"en": "{c} cities × {g} categories: {k} supply gaps for BD this week",
                 "zh": "{c} 城市 × {g} 品類中有 {k} 個供給缺口，列為本週 BD 優先"},
    "h_req": {"en": "{n} requests, {o} overdue; closed in {a} days on average",
              "zh": "{n} 張請求中 {o} 張逾期，平均 {a} 天結案"},
    "h_issue": {"en": "{n} merchant issues in one format; {t} is the most common",
                "zh": "{n} 筆商家問題用同一格式記錄，{t}最多"},
    "h_prod": {"en": "{n} system requests ranked by impact; the top 3 go to the product team first",
               "zh": "{n} 項系統需求依影響排序，前 3 項先送產品團隊"},
    "rules": {"en": "Rules", "zh": "規則"},
    "steps": {"en": "How it runs", "zh": "執行邏輯"},
    "only_flagged": {"en": "Show only rows that break a rule", "zh": "只顯示違規的列"},
    "issue_chart": {"en": "Issues by type", "zh": "各類問題筆數"},
    "download": {"en": "Download {f}", "zh": "下載 {f}"},
}

RULE_TEXT = {
    "camp": {
        "en": [f"Discount no more than {bd.RULES['campaign_max_discount']}%", f"Margin at least {bd.RULES['campaign_min_margin']}%",
               f"Taken down within {bd.RULES['campaign_delist_hours']} hours of the end date", "Required: cancellation policy, start and end dates"],
        "zh": [f"折扣不超過 {bd.RULES['campaign_max_discount']}%", f"毛利不低於 {bd.RULES['campaign_min_margin']}%",
               f"結束後 {bd.RULES['campaign_delist_hours']} 小時內下架", "必填：取消政策、起訖日"],
    },
    "supply": {
        "en": ["Products: below half the category median", "Bookable share: more than {g} points below the median ({m:.0f}%)",
               f"Price index above {bd.RULES['supply_max_price_index']} (competitors = 100)", "Recalculated every Monday"],
        "zh": ["商品數：低於同品類中位數的一半", "可訂率：低於中位數（{m:.0f}%）超過 {g} 個百分點",
               f"價格指數高於 {bd.RULES['supply_max_price_index']}（競品 = 100）", "每週一自動重算"],
    },
    "req": {
        "en": [f"Every request closed within {bd.RULES['request_due_days']} days", f"Overdue after {bd.RULES['request_due_days']} days, flagged automatically",
               f"Reminder when an open request has no update for {bd.RULES['request_stale_days']} days", "Duplicate merchants cleaned up monthly"],
        "zh": [f"每張請求 {bd.RULES['request_due_days']} 天內結案", f"超過 {bd.RULES['request_due_days']} 天自動標為逾期",
               f"未結請求 {bd.RULES['request_stale_days']} 天沒更新就提醒", "重複商家每月清一次"],
    },
    "issue": {
        "en": ["Who: merchant and issue type", "How bad: severity 1–5 and date reported", "Who owns it: owner and status",
               f"Severity {bd.RULES['issue_high_severity']}+ is high; safety is escalated the same day"],
        "zh": ["對象：商家、問題類型", "分級：嚴重度 1–5、發生日", "責任：負責人、狀態",
               f"嚴重度 {bd.RULES['issue_high_severity']} 以上為高；安全問題當天升級"],
    },
    "prod": {
        "en": ["Score = merchants affected × severity ÷ effort (S 1, M 2, L 3)", "Source: system problems that repeat in the issue log",
               "Exception: safety-related requests go first", "Reviewed with the PM every two weeks"],
        "zh": ["分數 = 影響商家數 × 嚴重度 ÷ 工作量（小 1、中 2、大 3）", "來源：問題紀錄裡重複出現的系統問題",
               "例外：安全相關直接排第一", "每兩週和 PM 對一次"],
    },
}
STEPS = {
    "camp": {"en": ["BD submits a campaign; it is checked automatically", "A failing campaign goes back to BD with the reason",
                    "When a rule changes, the SOP is updated and BD is told", "Rechecked after the fix; only passing campaigns go live"],
             "zh": ["BD 送出促銷，系統自動檢查", "違規退回 BD，附原因與修正建議", "規則變更時更新 SOP 並通知 BD", "修正後重新檢查，通過才上架"]},
    "supply": {"en": ["Recalculate the 30 cells weekly", "Flag gaps with the reason", "Send the gap list to each city's BD", "Check next week whether the numbers recover"],
               "zh": ["每週重算 30 格指標", "標出缺口並寫明原因", "缺口清單交給該城市 BD", "下週檢查指標是否回升"]},
    "req": {"en": ["BD files requests through one form", "Routed to an owner by type", "Daily reminders for overdue requests, listed in the weekly report", "Closed only when confirmed done, with a reply to BD"],
            "zh": ["BD 用統一表單提請求", "依類型自動分派負責人", "逾期每天提醒，週報列出", "確認完成才關單，回覆 BD"]},
    "issue": {"en": ["BD or customer service logs it in the shared format", "Routed to the owning team by type", "Safety escalated the same day", "Repeated system problems become product requests"],
              "zh": ["BD 或客服回報，套統一格式", "依類型分派負責團隊", "安全問題當天升級", "同類問題重複就列入產品需求"]},
    "prod": {"en": ["Collect system requests from the issue log", "Rank by score and confirm with the PM", "Report status to BD in the weekly report", "After launch, check that the issue type drops"],
             "zh": ["從問題紀錄彙整系統需求", "依分數排序，和 PM 確認", "狀態寫進週報回報 BD", "上線後檢查同類問題是否減少"]},
}

VALUES_ZH = {
    "Live": "上架中", "Scheduled": "已排程", "Closed": "已結案", "In progress": "處理中", "Open": "待處理",
    "In development": "開發中", "To assess": "待評估", "Yes": "是", "No": "否", "S": "小", "M": "中", "L": "大",
    "Kyoto": "京都", "Taipei": "台北", "Okinawa": "沖繩", "Seoul": "首爾", "Bangkok": "曼谷",
    "Water activities": "水上活動", "Outdoor & sports": "戶外運動", "Tours": "導覽行程", "Cruises": "遊船",
    "Cultural experiences": "文化體驗", "Massages": "按摩溫泉",
    "Campaign governance": "促銷活動檢查", "Supply scorecard": "供給評分卡", "Requests: price change": "請求：改價格",
    "Requests: duplicate merchants": "請求：重複商家", "Requests: contract change": "請求：改合約",
    **ISSUE_ZH,
}
COLS = {  # column -> (English, Chinese)
    "Campaign_ID": ("ID", "編號"), "Campaign": ("Campaign", "活動"), "Merchant": ("Merchant", "商家"),
    "Discount_Pct": ("Discount %", "折扣 %"), "Margin_Pct": ("Margin %", "毛利 %"), "Start_Date": ("Start", "開始"),
    "End_Date": ("End", "結束"), "Status": ("Status", "狀態"), "Cancellation_Policy": ("Cancellation policy", "取消政策"),
    "City": ("City", "城市"), "Category": ("Category", "品類"), "Products": ("Products", "商品數"),
    "Bookable_Pct": ("Bookable %", "可訂率 %"), "Price_Index": ("Price index", "價格指數"), "Conversion_Pct": ("Conversion %", "轉換率 %"),
    "Request_ID": ("ID", "編號"), "Type": ("Type", "類型"), "Requester": ("Requester", "提出人"), "Owner": ("Owner", "負責人"),
    "days": ("Days open", "已開天數"), "Opened": ("Opened", "開單日"), "Last_Update": ("Last update", "最後更新"), "Closed": ("Closed", "結案日"),
    "Issue_ID": ("ID", "編號"), "Issue_Type": ("Issue type", "問題類型"), "Severity": ("Severity", "嚴重度"),
    "Reported": ("Reported", "發生日"), "Resolution": ("Resolution", "解法"),
    "rank": ("Rank", "排序"), "Request": ("Request", "需求"), "Merchants_Affected": ("Merchants affected", "影響商家"),
    "Effort": ("Effort", "工作量"), "score": ("Score", "分數"), "Safety_Related": ("Safety", "安全相關"), "Source": ("Source", "來源"),
    "check": ("Check", "檢查結果"),
}
REQ_TYPE_EN = {"改價格": "Price change", "上新商品": "New product", "改合約資訊": "Contract change",
               "改商品頁": "Product page change", "修正重複商家": "Duplicate merchant fix"}
TEAM_EN = {"商品組": "Product team", "商務組": "Commercial team", "內容組": "Content team", "資料組": "Data team"}
CAMP_EN = {"春季早鳥": "Spring early bird", "櫻花季和服": "Cherry blossom kimono", "京都料理體驗": "Kyoto cooking",
           "暑假溯溪": "Summer canyoning", "雪季早鳥": "Snow season early bird", "秋季浮潛": "Autumn snorkeling",
           "賞鯨季開跑": "Whale season", "年末夜遊": "Year-end night cruise", "冬季溫泉": "Winter onsen",
           "韓服跨年": "New Year hanbok", "美食夜市團": "Night market food tour", "新年按摩": "New Year massage",
           "衝浪入門": "Surf starter", "茶道體驗": "Tea ceremony", "漢江夜景": "Han River at night",
           "陶藝週末": "Pottery weekend", "全票八折": "20% off all tickets", "一日遊早鳥": "Day trip early bird"}
PROD_EN = {"接送地點欄位改為必填": "Make pickup location a required field", "促銷上架前自動檢查": "Automatic check before a campaign goes live",
           "商家改價自助介面": "Self-service price changes for merchants", "重複商家自動合併": "Merge duplicate merchants automatically",
           "天候取消一鍵通知": "One-click weather cancellation notice", "商品頁多語系檢查": "Language check on product pages",
           "合約到期提醒": "Contract expiry reminders", "評論自動翻譯": "Automatic review translation", "供給缺口週報": "Weekly supply gap report"}


def _t(key: str, lang: str, **kw) -> str:
    s = TXT[key][lang]
    return s.format(**kw) if kw else s


def _localize(df: pd.DataFrame, lang: str) -> pd.DataFrame:
    df = df.copy()
    for col in df.columns:
        if col != "flag_codes" and not pd.api.types.is_numeric_dtype(df[col]):
            if lang == "zh":
                df[col] = df[col].map(lambda v: VALUES_ZH.get(v, v) if isinstance(v, str) else v)
            else:
                m = {**REQ_TYPE_EN, **TEAM_EN, **CAMP_EN, **PROD_EN}
                df[col] = df[col].map(lambda v: m.get(v, v) if isinstance(v, str) else v)
    return df


def _table(df: pd.DataFrame, cols: list[str], lang: str, key: str, highlight: bool = True,
           marks: list[bool] | None = None, mark_style: str = FLAG_BG) -> None:
    """Show a table with translated columns; rows in `marks` (default: rows with flags) get a background."""
    show = _localize(df, lang)
    if "flag_codes" in df:
        ok = "通過" if lang == "zh" else "OK"
        show["check"] = df["flag_codes"].map(lambda f: bd.flag_text(f, lang) if f else ok)
    if marks is None:
        marks = list(df["flag_codes"].map(bool)) if "flag_codes" in df else [False] * len(df)
    if highlight and st.toggle(_t("only_flagged", lang), key=f"bd-only-{key}"):
        keep = pd.Series(marks, index=show.index)
        show, marks = show[keep], [True] * int(keep.sum())
    show = show[[c for c in cols if c in show.columns]].reset_index(drop=True)
    show = show.rename(columns={c: COLS.get(c, (c, c))[1 if lang == "zh" else 0] for c in show.columns})
    styled = show.style.apply(lambda row: [mark_style if marks[row.name] else "" for _ in row], axis=1).format(precision=1)
    st.dataframe(styled, hide_index=True, width="stretch", height=min(36 * (len(show) + 1) + 4, 460))


def _rules(key: str, lang: str, **kw) -> None:
    left, right = st.columns(2)
    with left:
        st.markdown(f"**{_t('rules', lang)}**")
        st.markdown("\n".join(f"- {r.format(**kw)}" for r in RULE_TEXT[key][lang]))
    with right:
        st.markdown(f"**{_t('steps', lang)}**")
        st.markdown("\n".join(f"{i}. {s}" for i, s in enumerate(STEPS[key][lang], 1)))


def _download(name: str, lang: str) -> None:
    st.download_button(_t("download", lang, f=f"{name}.csv"), (bd.DATA / f"{name}.csv").read_bytes(),
                       f"{name}.csv", "text/csv", key=f"bd-dl-{name}")


def render(lang: str) -> None:
    s = bd.summary()
    st.caption(_t("intro", lang, d=bd.AS_OF.isoformat()))
    tabs = st.tabs([_t(k, lang) for k in ("t_camp", "t_supply", "t_req", "t_issue", "t_prod")])

    with tabs[0]:
        df = bd.check_campaigns(bd.load("campaigns"))
        st.markdown(f"#### {_t('h_camp', lang, n=s['campaigns'], k=s['campaigns_flagged'])}")
        _table(df, ["Campaign_ID", "Campaign", "Merchant", "Discount_Pct", "Margin_Pct", "Start_Date", "End_Date",
                    "Status", "check"], lang, "camp")
        _rules("camp", lang)
        _download("campaigns", lang)

    with tabs[1]:
        df = bd.check_supply(bd.load("supply_scorecard"))
        st.markdown(f"#### {_t('h_supply', lang, c=s['supply_cities'], g=s['supply_categories'], k=s['supply_gaps'])}")
        _table(df, ["City", "Category", "Products", "Bookable_Pct", "Price_Index", "Conversion_Pct", "check"], lang, "supply")
        _rules("supply", lang, m=s["bookable_median"], g=bd.RULES["supply_bookable_gap"])
        _download("supply_scorecard", lang)

    with tabs[2]:
        df = bd.check_requests(bd.load("requests"))
        st.markdown(f"#### {_t('h_req', lang, n=s['requests'], o=s['requests_overdue'], a=s['avg_close_days'])}")
        df = df.sort_values(["Status", "days"], ascending=[False, False])
        _table(df, ["Request_ID", "Type", "Requester", "Owner", "days", "Status", "check"], lang, "req")
        _rules("req", lang)
        _download("requests", lang)

    with tabs[3]:
        df = bd.check_issues(bd.load("issues"))
        top = ISSUE_ZH.get(s["top_issue_type"], s["top_issue_type"]) if lang == "zh" else s["top_issue_type"].lower()
        st.markdown(f"#### {_t('h_issue', lang, n=s['issues'], t=top)}")
        counts = df["Issue_Type"].value_counts().rename_axis("label").reset_index(name="n")
        counts["label"] = counts["label"].map(lambda v: ISSUE_ZH.get(v, v) if lang == "zh" else v)
        st.markdown(f"**{_t('issue_chart', lang)}**")
        base = alt.Chart(counts).encode(y=alt.Y("label:N", sort="-x", title=None),
                                        x=alt.X("n:Q", title=None, axis=alt.Axis(tickMinStep=1)))
        chart = (base.mark_bar(color=ACCENT, cornerRadiusEnd=4, height=16).encode(tooltip=["label:N", "n:Q"])
                 + base.mark_text(align="left", dx=4, color=INK_2, fontSize=11).encode(text="n:Q"))
        st.altair_chart(chart.properties(height=30 * len(counts) + 20, background="#ffffff",
                                         padding={"left": 12, "right": 12, "top": 12, "bottom": 12})
                        .configure_view(stroke=None)
                        .configure_axis(labelColor=INK_2, gridColor="#ececea", domainColor="#d6d6d2", labelLimit=260),
                        width="stretch")
        _table(df.sort_values(["Severity"], ascending=False),
               ["Issue_ID", "Merchant", "Issue_Type", "Severity", "Owner", "Status", "Resolution", "check"], lang, "issue")
        _rules("issue", lang)
        _download("issues", lang)

    with tabs[4]:
        df = bd.rank_product_queue(bd.load("product_queue"))
        st.markdown(f"#### {_t('h_prod', lang, n=s['product_items'])}")
        _table(df, ["rank", "Request", "Merchants_Affected", "Severity", "Effort", "score", "Status", "Source"],
               lang, "prod", highlight=False, marks=[r <= 3 for r in df["rank"]], mark_style="background-color: #dce8f7")
        _rules("prod", lang)
        _download("product_queue", lang)
