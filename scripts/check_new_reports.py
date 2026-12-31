"""
Quick check whether the daily update has any work to do, so the workflow can stop early
on days without a new report. Uses only the Python standard library: it runs before
any dependencies are installed.

There is work to do when:
  * the first page of the CBSL report listing has a PDF that is not in
    cbsl_report_index.tsv (a new report), or
  * a report from the last 14 days is in the index but has not been parsed yet
    (for example its download failed on an earlier run).

It also warns (a "WARNING: " line, which triggers the alert email) when the newest
report on the CBSL site is more than 7 days old.

If the CBSL site cannot be reached, it says there is work to do, so that the full
scraper runs and reports the problem properly.

Prints the result, and in GitHub Actions writes has_work=true/false to $GITHUB_OUTPUT.
"""
import csv
import datetime as dt
import html
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "cbsl_report_index.tsv"
CACHE = ROOT / "cbsl_output" / "parsed_cache"
NOT_FOUND = ROOT / "cbsl_output" / "not_found.txt"
LISTING = "https://www.cbsl.gov.lk/en/statistics/economic-indicators/price-report"
HEADERS = {  # the same headers as cbsl_price_scraper.py
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Referer": LISTING,
}
RECENT_DAYS = 14
STALE_DAYS = 7
MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def title_to_date(title):  # same rule as cbsl_price_scraper.title_to_date
    m = re.search(r"(\d{1,2})[\s.]+([A-Za-z]+|\d{1,2})[\s.]+(\d{4})", title)
    if not m:
        return None
    day, mon, year = m.groups()
    mon = int(mon) if mon.isdigit() else MONTHS.get(mon[:3].lower())
    try:
        return dt.date(int(year), mon, int(day))
    except (TypeError, ValueError):
        return None


def set_output(has_work):
    print(f"has_work={'true' if has_work else 'false'}")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"has_work={'true' if has_work else 'false'}\n")


def main():
    with open(INDEX, encoding="utf-8", newline="") as f:
        index = list(csv.DictReader(f, delimiter="\t"))
    known = {r["file"] for r in index}
    not_found = set(NOT_FOUND.read_text(encoding="utf-8").split()) if NOT_FOUND.exists() else set()

    # reports from the last 14 days that are listed but not parsed yet
    today = dt.date.today()
    pending = []
    for r in index:
        d = dt.date.fromisoformat(r["date"])
        cache = CACHE / (Path(f"{r['date']}__{r['file'].replace(' ', '_')}").stem + ".csv")
        if (today - d).days <= RECENT_DAYS and not cache.exists() and r["file"] not in not_found:
            pending.append(f"{r['date']} {r['file']}")

    try:
        req = urllib.request.Request(LISTING + "?page=0", headers=HEADERS)
        proxy = os.environ.get("CBSL_PROXY")  # set by get_proxy.py in the GitHub workflow
        handlers = [urllib.request.ProxyHandler({"http": proxy, "https": proxy})] if proxy else []
        with urllib.request.build_opener(*handlers).open(req, timeout=60) as resp:
            page = resp.read().decode("utf-8", errors="replace")
    except Exception as e:
        print(f"Could not read the CBSL listing ({e}); running the full update to report it.")
        set_output(True)
        return 0

    links = re.findall(r'<a[^>]+href="([^"]*/pricerpt/[^"]+\.pdf)"[^>]*>([^<]+)</a>', page, re.I)
    if not links:
        print("No report links found on the CBSL listing page; running the full update to report it.")
        set_output(True)
        return 0

    new, newest = [], None
    for href, title in links:
        fname = urllib.parse.unquote(href.split("/pricerpt/")[-1])
        d = title_to_date(html.unescape(title))
        if d and (newest is None or d > newest):
            newest = d
        if fname not in known:
            new.append(f"{d} {fname}")

    if newest and (today - newest).days > STALE_DAYS:
        print(f"WARNING: no new report listed on the CBSL site since {newest} "
              f"(more than {STALE_DAYS} days)")

    print(f"Newest report on the CBSL site: {newest}. New: {len(new)}. Pending retries: {len(pending)}.")
    for x in new + pending:
        print(f"  {x}")
    set_output(bool(new or pending))
    return 0


if __name__ == "__main__":
    sys.exit(main())
