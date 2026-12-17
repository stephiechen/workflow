"""Generate the five BD operations demo datasets in bd_data/.

All rows are invented. Merchants are the same 25 as merchants.csv. The numbers are
chosen so the rule checks in bd.py give the results shown in the portfolio deck
(as of Monday 14 December 2026):

  campaigns.csv         18 campaigns, 4 break a rule
  supply_scorecard.csv  5 cities x 6 categories = 30 cells, 3 gaps
  requests.csv          46 requests: 38 closed (3.8 days on average), 8 open, 5 overdue
  issues.csv            31 merchant issues, 6 of severity 4 or 5, meeting point the most common
  product_queue.csv     9 system requests, ranked by merchants x severity / effort

Run:  python tools/make_bd_data.py
"""
from __future__ import annotations

import csv
import datetime as dt
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "bd_data"
AS_OF = dt.date(2026, 12, 14)
rng = random.Random(23)


def d(s: str) -> dt.date:
    return dt.date.fromisoformat(s)


def write(name: str, rows: list[dict]) -> None:
    OUT.mkdir(exist_ok=True)
    with open(OUT / name, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


# ---------- campaigns.csv ----------
# (name, merchant, discount %, margin %, start, end, status, cancellation policy given)
CAMPAIGNS = [
    ("春季早鳥", "Blue Reef Dive Center", 20, 18, "2027-03-01", "2027-04-30", "Scheduled", "Yes"),
    ("櫻花季和服", "Sakura Kimono Rental", 35, 14, "2027-03-20", "2027-04-15", "Scheduled", "Yes"),
    ("京都料理體驗", "Kyoto Home Cooking Class", 25, 8, "2026-12-01", "2027-01-31", "Live", "Yes"),
    ("暑假溯溪", "Canyon Rush Adventures", 15, 22, "2027-07-01", "2027-08-31", "Scheduled", "Yes"),
    ("雪季早鳥", "Hokkaido Snow School", 40, 13, "2026-12-10", "2027-02-28", "Live", "Yes"),
    ("秋季浮潛", "Kerama Snorkel Tours", 10, 20, "2026-10-01", "2026-11-30", "Live", "Yes"),
    ("賞鯨季開跑", "Okinawa Whale Watch", 15, 19, "2027-01-05", "2027-03-31", "Scheduled", "Yes"),
    ("年末夜遊", "Chao Phraya Dinner Cruise", 20, 16, "2026-12-01", "2026-12-31", "Live", "Yes"),
    ("冬季溫泉", "Beitou Hot Spring Spa", 25, 15, "2026-12-01", "2027-02-28", "Live", "Yes"),
    ("韓服跨年", "Seoul Hanbok Studio", 30, 12, "2026-12-20", "2027-01-05", "Scheduled", "Yes"),
    ("美食夜市團", "Seoul Night Food Tour", 10, 21, "2026-11-15", "2027-01-15", "Live", "Yes"),
    ("新年按摩", "Bangkok Thai Massage House", 20, 17, "2026-12-26", "2027-01-10", "Scheduled", "Yes"),
    ("衝浪入門", "Bali Surf Academy", 15, 18, "2027-01-10", "2027-03-31", "Scheduled", "Yes"),
    ("茶道體驗", "Uji Tea Ceremony House", 10, 24, "2026-11-01", "2027-01-31", "Live", "Yes"),
    ("漢江夜景", "Han River Cruise", 20, 14, "2026-12-15", "2027-02-15", "Scheduled", "Yes"),
    ("陶藝週末", "Taipei Pottery Workshop", 15, 20, "2026-12-05", "2027-01-31", "Live", "Yes"),
    ("全票八折", "Bangkok Hop-On Bus", 20, 13, "2026-12-01", "2027-03-31", "Live", "Yes"),
    ("一日遊早鳥", "Kyoto Day Trip Express", 10, 19, "2027-02-01", "2027-04-30", "Scheduled", "Yes"),
]

# ---------- supply_scorecard.csv ----------
CITIES = ["Kyoto", "Taipei", "Okinawa", "Seoul", "Bangkok"]
CATS = ["Water activities", "Outdoor & sports", "Tours", "Cruises", "Cultural experiences", "Massages"]
PRODUCTS = {  # city -> products per category, in CATS order
    "Kyoto": [5, 6, 14, 4, 11, 6],
    "Taipei": [9, 10, 11, 5, 8, 9],
    "Okinawa": [12, 8, 9, 6, 5, 5],
    "Seoul": [6, 3, 13, 8, 10, 7],
    "Bangkok": [7, 7, 15, 9, 7, 12],
}
AVAIL = {  # bookable share, %
    "Kyoto": [79, 84, 86, 80, 84, 82],
    "Taipei": [83, 81, 85, 78, 82, 88],
    "Okinawa": [61, 80, 83, 79, 81, 84],
    "Seoul": [80, 79, 87, 85, 82, 83],
    "Bangkok": [78, 81, 86, 84, 80, 89],
}
PRICE = {  # price index, competitors = 100
    "Kyoto": [101, 99, 98, 104, 118, 102],
    "Taipei": [97, 96, 99, 101, 95, 98],
    "Okinawa": [101, 103, 100, 99, 102, 97],
    "Seoul": [99, 98, 97, 102, 100, 99],
    "Bangkok": [94, 96, 95, 98, 97, 93],
}

# ---------- requests.csv ----------
REQ_TYPES = {"改價格": "商品組", "上新商品": "商品組", "改合約資訊": "商務組", "改商品頁": "內容組", "修正重複商家": "資料組"}
REQUESTERS = ["BD Amy", "BD Ken", "BD Lin", "BD Mei"]
# Rows the deck shows: id -> (type, requester, days, status)
REQ_FIXED = {
    31: ("改價格", "BD Amy", 2, "In progress"),
    27: ("上新商品", "BD Ken", 8, "In progress"),
    24: ("改合約資訊", "BD Amy", 11, "In progress"),
    22: ("改商品頁", "BD Lin", 3, "Closed"),
    19: ("修正重複商家", "BD Ken", 6, "In progress"),
    16: ("改價格", "BD Lin", 1, "Closed"),
}
OPEN_EXTRA = {40: 7, 43: 9, 44: 1, 46: 4}  # other open requests: id -> days open (7 and 9 are overdue)

# ---------- issues.csv ----------
# (merchant, issue type, severity, status, owner) ; owner "" = not assigned yet
ISSUES = [
    ("Blue Reef Dive Center", "Meeting point & pickup", 4, "In progress", "Operations / Merchant"),
    ("Blue Reef Dive Center", "Meeting point & pickup", 4, "Open", "Operations / Merchant"),
    ("Kyoto Day Trip Express", "Meeting point & pickup", 3, "Closed", "Operations / Merchant"),
    ("Bangkok Hop-On Bus", "Meeting point & pickup", 3, "Closed", "Operations / Merchant"),
    ("Seoul Night Food Tour", "Meeting point & pickup", 2, "Closed", "Operations / Merchant"),
    ("Kerama Snorkel Tours", "Meeting point & pickup", 3, "Closed", "Operations / Merchant"),
    ("Phuket ATV Trails", "Meeting point & pickup", 4, "In progress", "Operations / Merchant"),
    ("Yangmingshan Hiking Co.", "Meeting point & pickup", 2, "Closed", "Operations / Merchant"),
    ("Nusa Penida Boat Charter", "Meeting point & pickup", 3, "Open", ""),
    ("Canyon Rush Adventures", "Safety concern", 5, "In progress", "BD + Trust & Safety (escalate)"),
    ("Canyon Rush Adventures", "Safety concern", 5, "Open", "BD + Trust & Safety (escalate)"),
    ("Sakura Kimono Rental", "Booking & redemption", 3, "Closed", "Customer Service / Product"),
    ("Han River Cruise", "Booking & redemption", 4, "In progress", "Customer Service / Product"),
    ("Beitou Hot Spring Spa", "Booking & redemption", 2, "Closed", "Customer Service / Product"),
    ("Bangkok Thai Massage House", "Booking & redemption", 2, "Closed", "Customer Service / Product"),
    ("Seoul Hanbok Studio", "Booking & redemption", 3, "Closed", "Customer Service / Product"),
    ("Kyoto Home Cooking Class", "Not as described", 3, "In progress", "Content / BD"),
    ("Kyoto Home Cooking Class", "Not as described", 3, "Open", "Content / BD"),
    ("Chao Phraya Dinner Cruise", "Not as described", 2, "Closed", "Content / BD"),
    ("Ubud Wellness Spa", "Not as described", 2, "Closed", "Content / BD"),
    ("Okinawa Whale Watch", "Weather & cancellation", 3, "Closed", "Operations / Customer Service"),
    ("Kerama Snorkel Tours", "Weather & cancellation", 3, "Closed", "Operations / Customer Service"),
    ("Keelung Coast Kayak", "Weather & cancellation", 2, "Closed", "Operations / Customer Service"),
    ("Bali Surf Academy", "Weather & cancellation", 2, "Open", ""),
    ("Cebu Zipline Park", "Guide & instructor", 3, "Closed", "BD (merchant quality)"),
    ("Phuket Muay Thai Camp", "Guide & instructor", 2, "Closed", "BD (merchant quality)"),
    ("Hokkaido Snow School", "Guide & instructor", 3, "In progress", "BD (merchant quality)"),
    ("Uji Tea Ceremony House", "Time slot & capacity", 2, "Closed", "Supply / Product (availability)"),
    ("Taipei Pottery Workshop", "Time slot & capacity", 2, "Closed", "Supply / Product (availability)"),
    ("Sakura Kimono Rental", "Language", 2, "In progress", "BD (merchant quality)"),
    ("Bangkok Hop-On Bus", "Price & value", 1, "Closed", "Pricing / BD"),
]
RESOLUTION = {
    "Meeting point & pickup": "補上集合點照片、地圖定位與當日聯絡電話",
    "Safety concern": "暫停新訂單，取得安全說明與裝備檢查紀錄後恢復",
    "Booking & redemption": "修正憑證同步，補發確認信並退款",
    "Not as described": "更新商品頁的時長、內容與照片",
    "Weather & cancellation": "約定出團標準，商品頁寫明改期規則",
    "Guide & instructor": "商家更換當班人員並加強訓練",
    "Time slot & capacity": "修正系統名額設定",
    "Language": "商品頁寫明實際可提供的語言",
    "Price & value": "移除現場加收費用",
}

# ---------- product_queue.csv ----------
# (request, merchants affected, severity 1-5, effort S/M/L, status, safety related, source issue type)
PRODUCT = [
    ("接送地點欄位改為必填", 9, 4, "S", "In development", "No", "Meeting point & pickup"),
    ("促銷上架前自動檢查", 18, 3, "M", "Scheduled", "No", "Campaign governance"),
    ("商家改價自助介面", 12, 2, "M", "Scheduled", "No", "Requests: price change"),
    ("重複商家自動合併", 6, 2, "L", "To assess", "No", "Requests: duplicate merchants"),
    ("天候取消一鍵通知", 5, 2, "S", "To assess", "No", "Weather & cancellation"),
    ("商品頁多語系檢查", 4, 1, "S", "To assess", "No", "Language"),
    ("合約到期提醒", 8, 1, "L", "To assess", "No", "Requests: contract change"),
    ("評論自動翻譯", 3, 1, "M", "To assess", "No", "Language"),
    ("供給缺口週報", 2, 1, "M", "To assess", "No", "Supply scorecard"),
]


def main() -> None:
    known = {r["Merchant"] for r in csv.DictReader(open(ROOT / "merchants.csv", encoding="utf-8"))}
    used = {c[1] for c in CAMPAIGNS} | {i[0] for i in ISSUES}
    assert used <= known, used - known

    write("campaigns.csv", [
        {"Campaign_ID": f"C-{i:02d}", "Campaign": n, "Merchant": m, "Discount_Pct": dis, "Margin_Pct": mar,
         "Start_Date": s, "End_Date": e, "Status": st, "Cancellation_Policy": pol}
        for i, (n, m, dis, mar, s, e, st, pol) in enumerate(CAMPAIGNS, 1)])

    conv = [2.1, 2.4, 2.8, 3.1, 3.4, 3.6, 3.9, 4.2, 4.5, 4.8]
    write("supply_scorecard.csv", [
        {"City": city, "Category": cat, "Products": PRODUCTS[city][j], "Bookable_Pct": AVAIL[city][j],
         "Price_Index": PRICE[city][j], "Conversion_Pct": rng.choice(conv)}
        for city in CITIES for j, cat in enumerate(CATS)])

    # Requests: 38 closed, average 3.8 days to close (144 days in all).
    closed_ids = [i for i in range(1, 47) if i not in OPEN_EXTRA and REQ_FIXED.get(i, ("", "", 0, "Closed"))[3] == "Closed"]
    free = [i for i in closed_ids if i not in REQ_FIXED]
    days = {i: rng.choice([2, 3, 3, 4, 4, 5, 5, 6]) for i in free}
    target = 144 - sum(REQ_FIXED[i][2] for i in closed_ids if i in REQ_FIXED)
    while sum(days.values()) != target:  # nudge until the total is exact, keeping 1-7 days
        i = rng.choice(free)
        step = 1 if sum(days.values()) < target else -1
        if 1 <= days[i] + step <= 7:
            days[i] += step
    rows = []
    for i in range(1, 47):
        if i in REQ_FIXED:
            typ, who, n, status = REQ_FIXED[i]
        else:
            typ, who = rng.choice(list(REQ_TYPES)), rng.choice(REQUESTERS)
            n, status = (OPEN_EXTRA[i], "In progress") if i in OPEN_EXTRA else (days[i], "Closed")
        if status == "Closed":
            opened = AS_OF - dt.timedelta(days=60 - i)          # older ids opened earlier
            closed = opened + dt.timedelta(days=n)
            updated = closed
        else:
            opened = AS_OF - dt.timedelta(days=n)
            closed = None
            updated = opened + dt.timedelta(days=min(n, 1 if n > 4 else n))  # long-open ones went quiet
        rows.append({"Request_ID": f"R-{i:03d}", "Type": typ, "Requester": who, "Owner": REQ_TYPES[typ],
                     "Opened": opened.isoformat(), "Last_Update": updated.isoformat(),
                     "Closed": closed.isoformat() if closed else "", "Status": status})
    write("requests.csv", rows)

    irows = []
    for i, (m, typ, sev, status, owner) in enumerate(ISSUES, 1):
        reported = AS_OF - dt.timedelta(days=rng.randint(3, 75))
        closed = reported + dt.timedelta(days=rng.randint(2, 9)) if status == "Closed" else None
        irows.append({"Issue_ID": f"I-{i:03d}", "Merchant": m, "Issue_Type": typ, "Severity": sev,
                      "Reported": reported.isoformat(), "Owner": owner, "Status": status,
                      "Resolution": RESOLUTION[typ] if status == "Closed" else "",
                      "Closed": closed.isoformat() if closed else ""})
    write("issues.csv", irows)

    write("product_queue.csv", [
        {"Request": r, "Merchants_Affected": n, "Severity": s, "Effort": e, "Status": st,
         "Safety_Related": saf, "Source": src}
        for r, n, s, e, st, saf, src in PRODUCT])
    print("Wrote", ", ".join(sorted(p.name for p in OUT.glob("*.csv"))))


if __name__ == "__main__":
    main()
