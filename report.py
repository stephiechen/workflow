"""Weekly report: run the triage workflow without the web app and send the result.

Runs the same steps as the app (classify, route, spike alerts, merchant health, action
tickets) and writes a Markdown report. Meant to run on a schedule (see
.github/workflows/weekly-report.yml), so nobody has to open the app to find out
which merchants need attention.

Where the report goes (each is optional, set as environment variables):
  REPORT_DIR          folder to save the report in (default: reports)
  GITHUB_STEP_SUMMARY set by GitHub Actions; the report is shown on the run's page
  SLACK_WEBHOOK_URL   posts a short summary to a Slack channel
  SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, REPORT_TO
                      emails the full report (REPORT_TO can list several addresses, comma-separated)

Data (optional):
  REVIEWS_CSV_URL     a CSV of reviews to download (e.g. a Google Sheet published as CSV);
                      default is the built-in experiences sample
  MERCHANTS_CSV_URL   a CSV with Merchant and Monthly_Bookings; default is merchants.csv
  ISSUE_TYPES         Experiences (default) or Theme parks
  ANTHROPIC_API_KEY   use AI classification instead of keyword rules

Run:  python report.py
"""
from __future__ import annotations

import datetime as dt
import io
import json
import os
import smtplib
import sys
import urllib.request
from email.message import EmailMessage
from pathlib import Path

import pandas as pd

import playbooks
import triage

HERE = Path(__file__).parent


def _download(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read()


def load() -> tuple[pd.DataFrame, pd.DataFrame | None, str]:
    url = os.environ.get("REVIEWS_CSV_URL")
    if url:
        data = triage.normalize(triage.read_csv_any(_download(url)), "Reviews")
        source = "REVIEWS_CSV_URL"
    else:
        data = triage.normalize(triage.read_csv_any((HERE / "sample_experiences.csv").read_bytes()), "Sample")
        source = "built-in experiences sample (invented data)"
    murl = os.environ.get("MERCHANTS_CSV_URL")
    if murl:
        merchants = triage.read_csv_any(_download(murl))
    elif not url:
        merchants = pd.read_csv(HERE / "merchants.csv")
    else:
        merchants = None
    return data, merchants, source


def analyze(data: pd.DataFrame, merchants: pd.DataFrame | None, tax: triage.Taxonomy,
            max_rating: int = 2, use_ai: bool = False):
    low = data[data["rating"].isna() | (data["rating"] <= max_rating)].reset_index(drop=True).copy()
    if use_ai:
        low["issue_type"] = triage.classify_ai(list(low["text"]), tax)
    else:
        low["issue_type"] = [triage.classify_rule(t, tax)[0] for t in low["text"]]
    result = triage.add_period(triage.route(low, triage.default_routing(tax)), "M")
    health = triage.merchant_health(result, data, merchants)
    spikes = triage.detect_spikes(result, window=3)
    return result, health, spikes


def _table(df: pd.DataFrame) -> str:
    if df.empty:
        return "_None._"
    cols = list(df.columns)
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        out.append("| " + " | ".join(str(r[c]).replace("|", "/") for c in cols) + " |")
    return "\n".join(out)


def build_report(result, health, spikes, source: str, method: str, today: dt.date) -> tuple[str, str]:
    """Return (full Markdown report, short summary for chat)."""
    periods = sorted(p for p in result["period"].unique() if p != "No date")
    latest = periods[-1] if periods else "—"
    manual = (result["issue_type"] == "Other").mean() if len(result) else 0
    flagged = health[health["status"] != "Normal"] if not health.empty else health
    intervene = health[health["status"] == "Intervene"] if not health.empty else health
    new_spikes = spikes[spikes["period"] == latest] if not spikes.empty else spikes

    lines = [
        f"# Review triage report — {today.isoformat()}",
        "",
        f"Data: {source}. Latest period in the data: **{latest}**. Classifier: {method}.",
        "",
        "## Summary",
        "",
        f"- Negative reviews classified: **{len(result):,}** ({manual:.0%} left for manual review)",
        f"- Merchants to act on: **{len(intervene)} intervene**, {len(flagged) - len(intervene)} watch, "
        f"out of {len(health)} with negative reviews",
        f"- Issue spikes in {latest}: **{len(new_spikes)}**",
        "",
        "## Merchants to act on",
        "",
    ]
    if flagged.empty:
        lines.append("_No merchants flagged._")
    else:
        t = flagged[["status", "merchant", "activity", "location", "index", "top_issue", "owner", "why"]].copy()
        t["index"] = t["index"].map(lambda v: f"{v:.1f}×")
        lines.append(_table(t.rename(columns={"index": "vs median"})))
    lines += ["", f"## Issue spikes in {latest}", "", _table(new_spikes), "",
              "## Workload by team", "",
              _table(result["team"].value_counts().rename_axis("team").reset_index(name="reviews")),
              "", "## Action tickets", ""]
    if flagged.empty:
        lines.append("_None._")
    else:
        lines.append("\n\n---\n\n".join(playbooks.ticket(r, result) for _, r in flagged.iterrows()))
    lines += ["", "---", "", "_Generated automatically by report.py. Thresholds and playbooks are starting points to tune._"]

    short = [f"*Review triage — {today.isoformat()}* (latest period {latest})",
             f"{len(result):,} negative reviews · {len(intervene)} merchant(s) to intervene · "
             f"{len(flagged) - len(intervene)} to watch · {len(new_spikes)} spike(s)"]
    for _, r in intervene.iterrows():
        short.append(f"• *{r['merchant']}* ({r['activity']}, {r['location']}): {r['why']} → {r['owner']}")
    return "\n".join(lines), "\n".join(short)


def send_slack(text: str) -> None:
    url = os.environ.get("SLACK_WEBHOOK_URL")
    if not url:
        return
    req = urllib.request.Request(url, data=json.dumps({"text": text}).encode(),
                                 headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=30)
    print("Posted summary to Slack.")


def send_email(subject: str, body: str, attachment: str, filename: str) -> None:
    host, to = os.environ.get("SMTP_HOST"), os.environ.get("REPORT_TO")
    if not (host and to):
        return
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = os.environ.get("SMTP_USER", "")
    msg["To"] = to
    msg.set_content(body + "\n\nFull report attached.")
    msg.add_attachment(attachment.encode("utf-8"), maintype="text", subtype="markdown", filename=filename)
    with smtplib.SMTP(host, int(os.environ.get("SMTP_PORT", "587")), timeout=60) as s:
        s.starttls()
        if os.environ.get("SMTP_USER"):
            s.login(os.environ["SMTP_USER"], os.environ.get("SMTP_PASSWORD", ""))
        s.send_message(msg)
    print(f"Emailed report to {to}.")


def main() -> int:
    tax = triage.TAXONOMIES.get(os.environ.get("ISSUE_TYPES", "Experiences"), triage.EXPERIENCES)
    use_ai = bool(os.environ.get("ANTHROPIC_API_KEY"))
    today = dt.date.today()

    data, merchants, source = load()
    result, health, spikes = analyze(data, merchants, tax, use_ai=use_ai)
    report, short = build_report(result, health, spikes, source,
                                 "AI (Claude)" if use_ai else "keyword rules", today)

    out_dir = HERE / os.environ.get("REPORT_DIR", "reports")
    out_dir.mkdir(exist_ok=True)
    name = f"report-{today.isoformat()}.md"
    (out_dir / name).write_text(report, encoding="utf-8")
    (out_dir / "latest.md").write_text(report, encoding="utf-8")
    print(f"Saved {out_dir / name}")
    print(short)

    summary_file = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_file:
        with open(summary_file, "a", encoding="utf-8") as f:
            f.write(report)

    errors = 0
    for send in (lambda: send_slack(short),
                 lambda: send_email(f"Review triage report {today.isoformat()}", short.replace("*", ""), report, name)):
        try:
            send()
        except Exception as e:  # a failed delivery should not hide the saved report
            print(f"Delivery failed: {e}", file=sys.stderr)
            errors += 1
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
