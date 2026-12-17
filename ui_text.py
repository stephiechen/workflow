"""Interface text in English and Traditional Chinese."""
from __future__ import annotations

import re

TEXT = {
    "title": {"en": "Review Triage", "zh": "評論分流"},
    "subtitle": {
        "en": "Reads negative traveler reviews, finds the merchants that need attention, and tells the right team what to do.",
        "zh": "自動讀取旅客負評，找出需要處理的商家，並告訴對的團隊該做什麼。",
    },
    "hero": {
        "en": "<b>{n_int}</b> merchant(s) need intervention and <b>{n_watch}</b> are on watch. "
              "{n_neg:,} negative reviews were read and {auto:.0%} were routed without a person.",
        "zh": "<b>{n_int}</b> 家商家需要介入，<b>{n_watch}</b> 家列入觀察。"
              "共讀取 {n_neg:,} 則負評，其中 {auto:.0%} 不需人工即完成分派。",
    },
    "hero_none": {
        "en": "No merchants flagged. {n_neg:,} negative reviews read.",
        "zh": "沒有需要處理的商家。共讀取 {n_neg:,} 則負評。",
    },
    "sample_note": {
        "en": "Demo data: invented merchants and reviews. Upload your own CSV in the sidebar (›).",
        "zh": "示範資料：商家與評論皆為虛構。可從側邊欄（›）上傳自己的 CSV。",
    },
    "m_reviews": {"en": "Reviews loaded", "zh": "載入評論"},
    "m_neg": {"en": "Negative reviews", "zh": "負評"},
    "m_manual": {"en": "Left for a person", "zh": "需人工判讀"},
    "m_saved": {"en": "Reading time saved", "zh": "省下閱讀時間"},
    "m_saved_help": {
        "en": "Reviews routed automatically × {m} min each. An estimate; change the minutes in the sidebar.",
        "zh": "自動分派的評論數 × 每則 {m} 分鐘。為估計值，可在側邊欄調整。",
    },
    "act_header": {"en": "Merchants to act on", "zh": "需要處理的商家"},
    "act_none": {"en": "No merchants flagged with the current settings.", "zh": "目前的設定下沒有需要處理的商家。"},
    "owner": {"en": "Owner", "zh": "負責團隊"},
    "top_issue": {"en": "Main issue", "zh": "主要議題"},
    "open_ticket": {"en": "Open action ticket", "zh": "開啟行動單"},
    "download_tickets": {"en": "Download all action tickets", "zh": "下載全部行動單"},
    "tab_health": {"en": "Merchant health", "zh": "商家健康度"},
    "tab_bd": {"en": "BD operations", "zh": "BD 營運"},
    "tab_issues": {"en": "Issues & trends", "zh": "議題與趨勢"},
    "tab_quality": {"en": "Accuracy", "zh": "準確率"},
    "tab_detail": {"en": "Reviews", "zh": "評論明細"},
    "tab_settings": {"en": "Settings & method", "zh": "設定與方法"},
    "health_explain": {
        "en": "**Score** = severity-weighted negative reviews per 100 {basis}. **vs median** = score ÷ the median merchant's score. "
              "**Intervene**: any safety report in the last 2 periods, ≥ {ii}× the median, or rising ≥ {tr}× while ≥ {wi}× the median. "
              "**Watch**: ≥ {wi}× the median, or rising from a low base.",
        "zh": "**分數** = 依嚴重度加權後，每 100 筆{basis}的負評數。**相對中位數** = 分數 ÷ 中位數商家的分數。"
              "**需介入**：最近 2 期有安全回報、達中位數 {ii} 倍以上，或已達 {wi} 倍且最新一期上升 {tr} 倍以上。"
              "**觀察**：達中位數 {wi} 倍以上，或從低點明顯上升。",
    },
    "basis_bookings": {"en": "bookings", "zh": "訂單"},
    "basis_reviews": {"en": "reviews", "zh": "評論"},
    "pick_merchant": {"en": "Merchant", "zh": "商家"},
    "merchant_trend": {"en": "Negative reviews by period", "zh": "各期負評"},
    "issues_by_type": {"en": "Issues by type", "zh": "各議題負評數"},
    "trend": {"en": "Trend: issues with spikes first, then the most frequent", "zh": "議題趨勢：優先顯示有暴增的議題，其次為最常見的議題"},
    "trend_note": {"en": "Ringed points are spikes: above {r}× the average of the previous {w} periods.",
                   "zh": "加框的點代表暴增：超過前 {w} 期平均的 {r} 倍。"},
    "by_group": {"en": "Share of each issue by {g}", "zh": "各{g}的議題占比"},
    "workload": {"en": "Workload by team", "zh": "各團隊工作量"},
    "spikes": {"en": "Spike alerts", "zh": "暴增警示"},
    "no_spikes": {"en": "No spikes with the current settings.", "zh": "目前的設定下沒有暴增。"},
    "no_dates": {"en": "No dates in the data, so trends are not available.", "zh": "資料沒有日期，無法顯示趨勢。"},
    "acc_caption": {
        "en": "How often the classifier agrees with labeled reviews. Upload your own labels (columns id, label) to check real data.",
        "zh": "分類結果與人工標註一致的比例。可上傳自己的標註（欄位 id、label）檢查真實資料。",
    },
    "acc_metric": {"en": "Agreement with labels", "zh": "與標註一致"},
    "acc_confusion": {
        "en": "Rows: label. Columns: what the classifier chose. The 'Other' column is reviews left for a person.",
        "zh": "列：標註答案。欄：分類器的判斷。「Other」欄是留給人工判讀的評論。",
    },
    "acc_upload": {"en": "Labeled reviews (CSV)", "zh": "人工標註（CSV）"},
    "acc_nomatch": {"en": "No review ids in the labels file match the classified reviews.", "zh": "標註檔的評論 id 與分類結果對不上。"},
    "download_reviews": {"en": "Download classified reviews (CSV)", "zh": "下載分類結果（CSV）"},
    "routing_title": {"en": "Routing rules and severity", "zh": "分派規則與嚴重度"},
    "routing_caption": {
        "en": "Edit which team owns each issue type and how much it weighs in the health score (1–5). Changes apply to the whole page.",
        "zh": "可修改每個議題的負責團隊，以及它在健康度分數中的權重（1–5），修改會套用到整個頁面。",
    },
    "method_title": {"en": "How it works", "zh": "運作方式"},
    "method": {
        "en": "1. Keep reviews at or below the rating threshold.\n"
              "2. Classify each by issue type (keyword rules, or Claude when an API key is set).\n"
              "3. Route each issue type to its owning team, with a severity weight.\n"
              "4. Score each merchant against the median merchant and its own trend.\n"
              "5. Write an action ticket for each flagged merchant from the playbook.\n"
              "6. Every Monday a scheduled job runs the same steps and sends the report (see the README).",
        "zh": "1. 篩選低於評分門檻的評論。\n"
              "2. 依議題分類（關鍵字規則；設定 API 金鑰後可改用 Claude）。\n"
              "3. 依議題分派給負責團隊，並套用嚴重度權重。\n"
              "4. 以中位數商家為基準計算每家商家的分數，並看自身趨勢。\n"
              "5. 依 playbook 為每家被標出的商家產生行動單。\n"
              "6. 每週一由排程自動執行同樣的步驟並寄出週報（見 README）。",
    },
    "source_link": {"en": "Source code and method on GitHub", "zh": "GitHub 上的原始碼與說明"},
    # sidebar
    "sb_data": {"en": "Data", "zh": "資料"},
    "sb_reviews": {"en": "Reviews", "zh": "評論"},
    "src_exp": {"en": "Sample: experiences", "zh": "範例：體驗"},
    "src_parks": {"en": "Sample: theme parks", "zh": "範例：主題樂園"},
    "src_upload": {"en": "Upload CSV files", "zh": "上傳 CSV"},
    "sb_upload": {"en": "Review files: any CSV with a review text column", "zh": "評論檔：任何含評論文字欄位的 CSV"},
    "sb_merchants": {"en": "Optional: merchant bookings (Merchant, Monthly_Bookings)",
                     "zh": "選填：商家訂單量（Merchant、Monthly_Bookings）"},
    "sb_types": {"en": "Issue types", "zh": "議題分類"},
    "sb_types_help": {"en": "Pick the issue types that match your reviews: Experiences for tours and activities, Theme parks for parks.",
                      "zh": "選擇符合評論內容的分類：體驗類活動選 Experiences，主題樂園選 Theme parks。"},
    "sb_types_fixed": {"en": "Issue types: {name} (set by the sample data)", "zh": "議題分類：{name}（依範例資料自動選擇）"},
    "tax_exp": {"en": "Experiences", "zh": "體驗"},
    "tax_parks": {"en": "Theme parks", "zh": "主題樂園"},
    "sb_filter": {"en": "Filter", "zh": "篩選"},
    "sb_rating": {"en": "Keep reviews rated at or below", "zh": "保留評分不高於"},
    "sb_max": {"en": "Maximum reviews to classify", "zh": "最多分類幾則"},
    "sb_classifier": {"en": "Classifier", "zh": "分類方式"},
    "sb_rules": {"en": "Keyword rules", "zh": "關鍵字規則"},
    "sb_ai_note": {"en": "AI classification turns on when ANTHROPIC_API_KEY is set on the server.",
                   "zh": "伺服器設定 ANTHROPIC_API_KEY 後可使用 AI 分類。"},
    "sb_spikes": {"en": "Spike alerts", "zh": "暴增警示"},
    "sb_period": {"en": "Period", "zh": "期間"},
    "sb_month": {"en": "Month", "zh": "月"},
    "sb_week": {"en": "Week", "zh": "週"},
    "sb_window": {"en": "Compare with previous periods", "zh": "與前幾期比較"},
    "sb_ratio": {"en": "Alert above baseline ×", "zh": "超過基準幾倍時警示"},
    "sb_min": {"en": "Minimum count for an alert", "zh": "警示的最低則數"},
    "sb_health": {"en": "Merchant health", "zh": "商家健康度"},
    "sb_ii": {"en": "Intervene at ≥ × median", "zh": "需介入：中位數的幾倍以上"},
    "sb_wi": {"en": "Watch at ≥ × median", "zh": "觀察：中位數的幾倍以上"},
    "sb_tr": {"en": "Rising when latest ≥ × earlier average", "zh": "最新一期達先前平均幾倍視為上升"},
    "sb_time": {"en": "Time saved", "zh": "省下的時間"},
    "sb_minutes": {"en": "Minutes to read and route one review by hand", "zh": "人工讀完並分派一則評論的分鐘數"},
    "upload_prompt": {"en": "Upload one or more CSV files in the sidebar, or switch to sample data.",
                      "zh": "請在側邊欄上傳 CSV，或切換回範例資料。"},
}

STATUS = {
    "Intervene": {"en": "Intervene", "zh": "需介入", "icon": "⛔"},
    "Watch": {"en": "Watch", "zh": "觀察", "icon": "⚠️"},
    "Normal": {"en": "Normal", "zh": "正常", "icon": "✓"},
}

ISSUE_ZH = {
    "Safety concern": "安全疑慮",
    "Meeting point & pickup": "集合點／接送",
    "Booking & redemption": "預訂與兌換",
    "Not as described": "與描述不符",
    "Weather & cancellation": "天候取消",
    "Guide & instructor": "導遊與教練",
    "Time slot & capacity": "時段與名額",
    "Language": "語言溝通",
    "Price & value": "價格與價值",
    "Queues": "排隊",
    "Crowds": "人潮",
    "Transport": "交通",
    "Food & beverage": "餐飲",
    "Staff & service": "員工與服務",
    "Other": "其他（人工判讀）",
}

COLUMNS_ZH = {
    "status": "狀態", "merchant": "商家", "activity": "活動", "location": "地點",
    "negative_reviews": "負評數", "index": "相對中位數", "latest_period": "最新一期",
    "prev_avg": "先前平均", "top_issue": "主要議題", "top_issue_share": "占比",
    "owner": "負責團隊", "why": "原因", "score_per_100_bookings": "每百筆訂單分數",
    "score_per_100_reviews": "每百則評論分數",
}


def secs(x: float, lang: str) -> str:
    if x < 0.1:
        return "不到 0.1 秒" if lang == "zh" else "under 0.1 s"
    return f" {x:.1f} 秒" if lang == "zh" else f"{x:.1f} s"


def t(key: str, lang: str, **kw) -> str:
    s = TEXT[key][lang]
    return s.format(**kw) if kw else s


def issue(name: str, lang: str) -> str:
    return ISSUE_ZH.get(name, name) if lang == "zh" else name


def status(name: str, lang: str, icon: bool = True) -> str:
    s = STATUS[name]
    return f"{s['icon']} {s[lang]}" if icon else s[lang]


def why(text: str, lang: str) -> str:
    """Translate the reason text produced by triage.merchant_health."""
    if lang != "zh" or not text:
        return text
    text = re.sub(r"(\d+) critical report\(s\): (.+?)(;|$)",
                  lambda m: f"{m.group(1)} 則重大回報：{'、'.join(issue(x.strip(), 'zh') for x in m.group(2).split(','))}{m.group(3)}",
                  text)
    text = re.sub(r"([\d.]+)× the median merchant", r"中位數的 \1 倍", text)
    text = re.sub(r"rising: latest period (\d+) vs avg ([\d.]+) \(new\)", r"上升：最新一期 \1 則（先前為 0）", text)
    text = re.sub(r"rising: latest period (\d+) vs avg ([\d.]+) \(([\d.]+)×\)", r"上升：最新一期 \1 則，先前平均 \2（\3 倍）", text)
    return text.replace("; ", "；")
