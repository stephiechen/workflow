"""Playbooks: what to do about each issue type, and a draft message to the merchant.

Each entry has an internal action (for the owning team) and a merchant message
in English and Traditional Chinese. Placeholders: {merchant}, {activity}, {count}.
Edit these to match your own process; the app only fills in the blanks.
"""
from __future__ import annotations

import pandas as pd

PLAYBOOKS: dict[str, dict[str, str]] = {
    "Safety concern": {
        "action": "Escalate today. Pause new bookings if the reports are credible, ask the merchant for "
                  "equipment and briefing records, and contact affected travelers.",
        "action_zh": "當天升級處理。若回報可信先暫停新訂單，要求商家提供裝備與行前安全說明紀錄，並聯絡受影響旅客。",
        "msg_en": "Dear {merchant} team, we received {count} traveler report(s) of safety concerns on {activity}. "
                  "Please share your safety briefing and equipment check records within 24 hours. "
                  "We may pause new bookings until we have reviewed them together.",
        "msg_zh": "{merchant} 您好：我們收到 {count} 則旅客對「{activity}」的安全疑慮回報。"
                  "請於 24 小時內提供行前安全說明與裝備檢查紀錄，我們可能在共同檢視前暫停新訂單。",
    },
    "Meeting point & pickup": {
        "action": "Check the meeting point text, map pin and photos on the listing; confirm pickup times and a "
                  "same-day contact number with the merchant.",
        "action_zh": "檢查商品頁的集合點說明、地圖定位與照片；與商家確認接送時間與當日聯絡電話。",
        "msg_en": "Dear {merchant} team, {count} travelers had trouble with the meeting point or pickup for "
                  "{activity} recently. Could you send us a photo of the meeting point, an exact map pin and a "
                  "same-day contact number? We will update the listing and voucher.",
        "msg_zh": "{merchant} 您好：近期有 {count} 位旅客在「{activity}」的集合或接送上遇到問題。"
                  "能否提供集合點照片、精確地圖定位與當日聯絡電話？我們會更新商品頁與憑證。",
    },
    "Booking & redemption": {
        "action": "Check voucher and booking sync with the merchant system; look for failed confirmations "
                  "and open refund cases.",
        "action_zh": "檢查憑證與商家系統的訂單同步，找出確認失敗的訂單與未結的退款案件。",
        "msg_en": "Dear {merchant} team, {count} travelers could not redeem their booking for {activity}. "
                  "Could you confirm how your staff check Klook vouchers, and whether bookings reach you in time?",
        "msg_zh": "{merchant} 您好：有 {count} 位旅客無法兌換「{activity}」的訂單。"
                  "請確認現場人員核對 Klook 憑證的方式，以及訂單是否及時同步到您的系統。",
    },
    "Not as described": {
        "action": "Compare the listing (photos, duration, inclusions) with what travelers describe; correct the "
                  "listing or ask the merchant to restore what was promised.",
        "action_zh": "比對商品頁（照片、時長、內含項目）與旅客描述，修正商品頁或要求商家恢復承諾的內容。",
        "msg_en": "Dear {merchant} team, {count} travelers said {activity} did not match the listing. "
                  "Has anything changed (duration, stops, menu, group size)? We would like to update the listing "
                  "so expectations match.",
        "msg_zh": "{merchant} 您好：有 {count} 位旅客反映「{activity}」與商品頁描述不符。"
                  "請問時長、行程、菜單或人數是否有調整？我們希望更新商品頁，讓旅客的期待與實際一致。",
    },
    "Weather & cancellation": {
        "action": "Agree a weather policy with the merchant (go / no-go rule, notice period) and show the "
                  "reschedule and refund rules on the listing.",
        "action_zh": "與商家約定天候政策（出團判斷標準、提前通知時間），並在商品頁寫明改期與退款規則。",
        "msg_en": "Dear {merchant} team, {count} travelers were affected by weather changes on {activity}. "
                  "Could we agree a go / no-go rule and a notice time (e.g. 24 hours) so we can offer "
                  "rescheduling earlier?",
        "msg_zh": "{merchant} 您好：有 {count} 位旅客的「{activity}」受到天候影響。"
                  "能否約定出團判斷標準與通知時間（例如 24 小時前），讓我們能更早協助旅客改期？",
    },
    "Guide & instructor": {
        "action": "Share the feedback with the merchant, ask which guides were on duty and agree a "
                  "follow-up check.",
        "action_zh": "將回饋轉給商家，確認當班導遊或教練，並約定後續追蹤。",
        "msg_en": "Dear {merchant} team, {count} travelers gave feedback about the guide or instructor on "
                  "{activity}. We have attached the comments. Could you review them with your team and let us "
                  "know what you will change?",
        "msg_zh": "{merchant} 您好：有 {count} 位旅客對「{activity}」的導遊或教練提出回饋，附上評論內容。"
                  "請與團隊檢視，並告訴我們預計如何改善。",
    },
    "Time slot & capacity": {
        "action": "Compare the capacity set in the system with the real group size; fix the availability "
                  "settings or slot times.",
        "action_zh": "比對系統設定的名額與實際團體人數，修正可訂名額或時段設定。",
        "msg_en": "Dear {merchant} team, {count} travelers reported overbooked or changed time slots on "
                  "{activity}. Could you confirm the real capacity per slot so we can update availability?",
        "msg_zh": "{merchant} 您好：有 {count} 位旅客反映「{activity}」超賣或時段被更動。"
                  "請確認每個時段的實際名額，我們會更新可訂狀態。",
    },
    "Language": {
        "action": "Check whether the listing promises a language the merchant cannot provide; add the real "
                  "languages to the listing or offer translated instructions.",
        "action_zh": "確認商品頁是否承諾了商家無法提供的語言；寫明實際語言，或提供翻譯版的說明。",
        "msg_en": "Dear {merchant} team, {count} travelers had trouble understanding the instructions on "
                  "{activity}. Which languages can your staff offer? We can also help prepare a translated "
                  "instruction card.",
        "msg_zh": "{merchant} 您好：有 {count} 位旅客在「{activity}」中聽不懂說明。"
                  "請問現場可提供哪些語言？我們也可以協助製作翻譯版說明卡。",
    },
    "Price & value": {
        "action": "Look for fees charged on site that are not on the listing; review price against "
                  "comparable products.",
        "action_zh": "找出現場加收但商品頁未列出的費用，並與同類商品比較價格。",
        "msg_en": "Dear {merchant} team, {count} travelers mentioned extra charges or poor value on {activity}. "
                  "Are any fees collected on site? We need all costs shown on the listing.",
        "msg_zh": "{merchant} 您好：有 {count} 位旅客反映「{activity}」有額外收費或不划算。"
                  "請問現場是否另外收費？所有費用都需要在商品頁上列明。",
    },
}

GENERIC = {
    "action": "Read the reviews and decide the owner by hand.",
    "action_zh": "人工閱讀評論並決定負責人。",
    "msg_en": "Dear {merchant} team, {count} travelers left negative feedback on {activity}. "
              "We have attached the comments and would like to discuss them with you.",
    "msg_zh": "{merchant} 您好：有 {count} 位旅客對「{activity}」留下負面回饋，附上評論內容，希望與您討論。",
}


def get(issue_type: str) -> dict[str, str]:
    return PLAYBOOKS.get(issue_type, GENERIC)


def ticket(merchant_row: pd.Series, reviews: pd.DataFrame, n_examples: int = 3, level: int = 2,
           title: bool = True, summary: bool = True) -> str:
    """Build a Markdown action ticket for one merchant from its health row and its negative reviews."""
    m = merchant_row["merchant"]
    activity = merchant_row.get("activity") or "your activity"
    g = reviews[reviews["merchant"] == m]
    counts = g["issue_type"].value_counts()
    where = ", ".join(x for x in (merchant_row.get("category", ""), merchant_row.get("location", "")) if x and x != m)
    h = "#" * level
    lines = ([f"{h} {m} — {merchant_row['status']}"] if title else []) + ([
        f"- Activity: {merchant_row.get('activity') or '—'}" + (f" ({where})" if where else ""),
        f"- Why flagged: {merchant_row.get('why') or '—'}",
        f"- Owner: {merchant_row.get('owner', '')}",
        "",
    ] if summary else []) + [
        "| Issue type | Reviews |",
        "|---|---|",
    ] + [f"| {k} | {v} |" for k, v in counts.items()]

    for issue in [i for i in counts.index if i != "Other"][:2] or list(counts.index[:1]):
        pb = get(issue)
        n = int(counts[issue])
        fill = {"merchant": m, "activity": activity.lower() if activity != "your activity" else activity, "count": n}
        examples = g[g["issue_type"] == issue].sort_values("date", ascending=False)["text"].drop_duplicates().head(n_examples)
        lines += [
            "",
            f"{h}# {issue} ({n})",
            f"**Action:** {pb['action']}",
            f"**行動：** {pb['action_zh']}",
            "",
            "**Example reviews:**",
        ] + [f"> {t}" for t in examples] + [
            "",
            "**Draft message to merchant (EN):**",
            "",
            pb["msg_en"].format(**fill),
            "",
            "**給商家的訊息草稿（中文）：**",
            "",
            pb["msg_zh"].format(**fill),
        ]
    return "\n".join(lines)
