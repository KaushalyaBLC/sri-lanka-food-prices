#!/usr/bin/env python3
"""
CBSL Daily Price Report -> Excel  (full history)

Downloads every Central Bank of Sri Lanka "Daily Price Report" PDF (Aug 2016 to
today, about 2,500 files) and extracts the "Wholesale and Retail Prices:
Selected Food Commodities" table into Excel / CSV.

Coverage of the extraction:
  * Jul 2020 -> today (2-page daily layout): fully extracted.
  * Aug 2016 -> Jun 2020 (older 4-6 page layouts): PDFs are downloaded and kept,
    and listed in the "log" sheet as "older layout"; they need a separate parser.

File names on the CBSL site changed many times (50+ patterns), so the script
does not guess names. It uses the report list in cbsl_report_index.tsv (kept
next to this script) and can refresh that list from the CBSL website.

Install:
    pip install -r requirements.txt

Usage:
    python cbsl_price_scraper.py                     # everything, full history
    python cbsl_price_scraper.py --refresh-index     # also fetch new reports added since the index was made
    python cbsl_price_scraper.py --start 2024-01-01  # only part of the history
    python cbsl_price_scraper.py --no-download       # only parse PDFs already downloaded

Reports already in parsed_cache/ are not downloaded or parsed again, so the PDFs
can be deleted after parsing (the GitHub workflow keeps only the cache).

Outputs (in the --out-dir folder, default "cbsl_output"):
    cbsl_prices.xlsx   sheets: prices (long table), wide (date x item/market), log
    cbsl_prices.csv    the same long table, faster to load in Python/Power BI
    monthly/YYYY-MM.csv  the same table split by month
Re-running is cheap: downloaded PDFs and parsed results are cached.

Proxy:
    HTTP_PROXY / HTTPS_PROXY are read from the environment (set by
    scripts/get_proxy.py in the GitHub workflow). If the proxy dies mid-run,
    the scraper asks scripts/get_proxy.py for a fresh one and retries.
"""

import argparse
import datetime as dt
import html
import os
import re
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

import pandas as pd
import pdfplumber
import requests

SITE = "https://www.cbsl.gov.lk"
LISTING = SITE + "/en/statistics/economic-indicators/price-report"
BASE = SITE + "/sites/default/files/cbslweb_documents/statistics/pricerpt/"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Referer": LISTING,
}
HERE = Path(__file__).resolve().parent
INDEX_FILE = HERE / "cbsl_report_index.tsv"
NAMES_FILE = HERE / "item_names.csv"
MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}

# The table has 5 column pairs (previous / today), numbered 0..4 left to right.
# Which market each pair means depends on the section.
DEFAULT_PAIRS = {
    0: ("Wholesale", "Pettah"),
    1: ("Wholesale", "Dambulla"),
    2: ("Retail", "Pettah"),
    3: ("Retail", "Dambulla"),
    4: ("Retail", "Narahenpita"),
}
SECTION_PAIRS = {
    "VEGETABLES": DEFAULT_PAIRS,
    "OTHER": DEFAULT_PAIRS,
    "FRUITS": DEFAULT_PAIRS,
    "RICE": {**DEFAULT_PAIRS, 1: ("Wholesale", "Marandagahamula")},
    "FISH": {0: ("Wholesale", "Peliyagoda"), 1: ("Wholesale", "Negombo"),
             2: ("Retail", "Pettah"), 3: ("Retail", "Negombo"),
             4: ("Retail", "Narahenpita")},
}
SECTIONS = set(SECTION_PAIRS)
MARKET_WORDS = {"Pettah", "Dambulla", "Narahenpita", "Marandagahamula", "Peliyagoda", "Negombo"}
NUM_RE = re.compile(r"^-?[\d,]+(\.\d+)?$")
OUT_COLS = ["date", "section", "item", "unit", "price_type", "market", "prev_price", "price", "source_file"]


# ================================================================ proxy
def _proxy_from_env():
    """Return the proxy URL configured in the environment, or None."""
    return (os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
            or os.environ.get("HTTP_PROXY") or os.environ.get("http_proxy"))


def _refresh_proxy():
    """Ask scripts/get_proxy.py for a new working proxy; return it or None."""
    script = HERE / "scripts" / "get_proxy.py"
    if not script.exists():
        return None
    try:
        out = subprocess.check_output(
            [sys.executable, str(script), "--print-env"],
            text=True, timeout=120, stderr=subprocess.DEVNULL,
        )
        for line in out.splitlines():
            if line.startswith("export HTTPS_PROXY="):
                return line.split("=", 1)[1].strip()
    except Exception:
        pass
    return None


def _looks_like_proxy_error(e):
    name = type(e).__name__
    msg = str(e).lower()
    return ("ProxyError" in name) or ("proxy" in msg) or ("tunnel" in msg)


# ================================================================ warnings
FIRST_2PAGE_REPORT = dt.date(2020, 7, 28)
RECENT_DAYS = 14        # download problems are reported only for reports this recent
MIN_ROWS = 25           # a new report with fewer rows is reported (lockdown days had ~30)
STALE_DAYS = 7          # no new report listed for this long is reported


def warn(msg):
    """Print a warning the workflow (and run_daily.py) turns into an alert email."""
    print(f"WARNING: {msg}")
    if os.environ.get("GITHUB_ACTIONS"):  # also shown on the workflow run's summary page
        print(f"::warning::{msg}")


# ================================================================ report index
def title_to_date(title):
    m = re.search(r"(\d{1,2})[\s.]+([A-Za-z]+|\d{1,2})[\s.]+(\d{4})", title)
    if not m:
        return None
    day, mon, year = m.groups()
    mon = int(mon) if mon.isdigit() else MONTHS.get(mon[:3].lower())
    try:
        return dt.date(int(year), mon, int(day))
    except (TypeError, ValueError):
        return None


def load_index():
    if not INDEX_FILE.exists():
        return pd.DataFrame(columns=["date", "file"])
    df = pd.read_csv(INDEX_FILE, sep="\t", dtype=str)
    df["date"] = pd.to_datetime(df["date"]).dt.date
    return df


def refresh_index(session, delay):
    """Read the CBSL listing pages (newest first) until we reach reports we already know."""
    known = load_index()
    known_files = set(known["file"])
    new, page = [], 0
    link_re = re.compile(r'<a[^>]+href="([^"]*/pricerpt/[^"]+\.pdf)"[^>]*>([^<]+)</a>', re.I)
    while True:
        r = session.get(LISTING, params={"page": page}, headers=HEADERS, timeout=60)
        r.raise_for_status()
        links = link_re.findall(r.text)
        if not links:
            break
        fresh = 0
        for href, title in links:
            fname = urllib.parse.unquote(href.split("/pricerpt/")[-1])
            if fname in known_files:
                continue
            d = title_to_date(html.unescape(title))
            if d:
                new.append({"date": d, "file": fname})
                known_files.add(fname)
                fresh += 1
        print(f"listing page {page}: {fresh} new")
        if fresh == 0 and len(known):
            break  # reached reports we already have
        page += 1
        time.sleep(delay)
    if new:
        df = pd.concat([pd.DataFrame(new), known]).sort_values("date", ascending=False)
        df.assign(date=df["date"].astype(str)).to_csv(INDEX_FILE, sep="\t", index=False)
        print(f"Added {len(new)} reports to {INDEX_FILE.name}")
    return load_index()


# ================================================================ download
def local_name(row):
    return f"{row['date']}__{row['file'].replace(' ', '_')}"


def cache_path(cache_dir, row):
    return cache_dir / (Path(local_name(row)).stem + ".csv")


def download_all(index, pdf_dir, cache_dir, delay, session):
    """Download missing PDFs. Files the site answers 404 for are listed in
    not_found.txt and skipped on later runs (delete that file to retry them)."""
    pdf_dir.mkdir(parents=True, exist_ok=True)
    nf_file = pdf_dir.parent / "not_found.txt"
    not_found = set(nf_file.read_text(encoding="utf-8").splitlines()) if nf_file.exists() else set()
    status = {f: "HTTP 404 (skipped)" for f in not_found}
    todo = [r for _, r in index.iterrows()
            if not (pdf_dir / local_name(r)).exists()
            and not cache_path(cache_dir, r).exists()
            and r["file"] not in not_found]
    print(f"{len(index) - len(todo)} reports already downloaded, parsed or known missing, "
          f"{len(todo)} to fetch")
    for i, r in enumerate(todo, 1):
        url = BASE + urllib.parse.quote(r["file"])
        try:
            resp = session.get(url, headers=HEADERS, timeout=90)
            if resp.status_code == 200 and resp.content[:4] == b"%PDF":
                # write to a temp file first so a failed write never leaves a truncated PDF
                target = pdf_dir / local_name(r)
                tmp = target.with_suffix(".part")
                try:
                    tmp.write_bytes(resp.content)
                    tmp.replace(target)
                finally:
                    tmp.unlink(missing_ok=True)
                status[r["file"]] = "downloaded"
            else:
                status[r["file"]] = f"HTTP {resp.status_code}"
                if resp.status_code == 404:
                    not_found.add(r["file"])
        except requests.RequestException as e:
            status[r["file"]] = f"error: {e}"
            # A dead proxy looks like a connection error on every file. Swap it for a
            # fresh one once so the rest of the run can continue.
            if _looks_like_proxy_error(e):
                new_proxy = _refresh_proxy()
                if new_proxy:
                    session.proxies.update({"http": new_proxy, "https": new_proxy})
                    print(f"Switched proxy to: {new_proxy}")
        print(f"[{i}/{len(todo)}] {r['date']} {r['file']}: {status[r['file']]}")
        recent = (dt.date.today() - r["date"]).days <= RECENT_DAYS
        if recent and status[r["file"]] != "downloaded":
            warn(f"could not download the {r['date']} report ({r['file']}): {status[r['file']]}")
        time.sleep(delay)
    if not_found:
        nf_file.write_text("\n".join(sorted(not_found)) + "\n", encoding="utf-8", newline="\n")
    return status


# ================================================================ parsing
def _merge_words(words):
    """Group words into lines and glue pieces the PDF split apart (e.g. '5' + '50.00')."""
    groups = []  # words within 4pt vertically = same line (highlighted cells sit ~1pt off)
    for w in sorted(words, key=lambda w: w["top"]):
        if groups and w["top"] - groups[-1][0]["top"] <= 4:
            groups[-1].append(w)
        else:
            groups.append([w])
    out = []
    for g in groups:
        merged = []
        for w in sorted(g, key=lambda w: w["x0"]):
            if merged and w["x0"] - merged[-1]["x1"] < 1.0:
                merged[-1]["text"] += w["text"]
                merged[-1]["x1"] = w["x1"]
            else:
                merged.append(dict(text=w["text"], x0=w["x0"], x1=w["x1"], top=w["top"]))
        out.append(merged)
    return out


def _to_num(s):
    s = s.strip()
    if s.lower().startswith("n.a"):
        return None
    if NUM_RE.match(s):
        return float(s.replace(",", ""))
    return "BAD"


class OlderLayout(Exception):
    pass


def parse_pdf(path):
    """Rows from the price table of a 2-page daily report (Jul 2020 onward)."""
    with pdfplumber.open(path) as pdf:
        n = len(pdf.pages)
        if n != 2:
            raise OlderLayout(f"older layout ({n} pages)")
        lines = _merge_words(pdf.pages[1].extract_words(x_tolerance=1))

    today_x, unit_x0, header_bottom = [], None, None
    for ln in lines[:15]:
        t = [w for w in ln if w["text"] == "Today"]
        if len(t) == 5:
            today_x = [(w["x0"] + w["x1"]) / 2 for w in t]
            header_bottom = ln[0]["top"]
        for w in ln:
            if w["text"] == "Unit" and unit_x0 is None:
                unit_x0 = w["x0"]
    if len(today_x) != 5 or unit_x0 is None:
        raise OlderLayout("table header not found")
    pitch = (today_x[-1] - today_x[0]) / 4
    centres = []
    for tx in today_x:
        centres += [tx - pitch / 2, tx]  # previous, today
    first_col_left = centres[0] - pitch / 4

    rows, section, pairs = [], None, DEFAULT_PAIRS
    for ln in lines:
        if ln[0]["top"] <= header_bottom:
            continue
        joined = "".join(w["text"] for w in ln).upper()
        if joined in SECTIONS:
            section, pairs = joined, dict(SECTION_PAIRS[joined])
            continue
        if all(w["text"] in MARKET_WORDS for w in ln):  # market sub-header inside a section
            for w in ln:
                cx = (w["x0"] + w["x1"]) / 2
                pair = min(range(5), key=lambda i: abs((centres[2 * i] + centres[2 * i + 1]) / 2 - cx))
                pairs[pair] = (pairs[pair][0], w["text"])
            continue
        if section is None:
            continue
        unit_words = [w for w in ln if unit_x0 - 15 <= w["x0"] < first_col_left and w["text"].startswith("Rs")]
        if not unit_words:
            continue  # legend / notes
        item = " ".join(w["text"] for w in ln if w["x1"] <= unit_words[0]["x0"]).strip()
        values = {}
        for w in ln:
            if w["x0"] < first_col_left:
                continue
            v = _to_num(w["text"])
            if v == "BAD":
                continue
            cx = (w["x0"] + w["x1"]) / 2
            values[min(range(10), key=lambda i: abs(centres[i] - cx))] = v
        for p in range(5):
            prev_v, today_v = values.get(2 * p, "missing"), values.get(2 * p + 1, "missing")
            if prev_v == "missing" and today_v == "missing":
                continue  # grey cell: market not covered for this item
            prev_v = None if prev_v == "missing" else prev_v
            today_v = None if today_v == "missing" else today_v
            if prev_v is None and today_v is None:
                continue  # "n.a." on both days
            ptype, market = pairs[p]
            rows.append(dict(section=section.title(), item=item, unit=unit_words[0]["text"],
                             price_type=ptype, market=market, prev_price=prev_v, price=today_v))
    if not rows:
        raise ValueError("no rows parsed")
    return rows


def parse_with_cache(pdf_path, report_date, cache_dir):
    cache = cache_dir / (pdf_path.stem + ".csv")
    if cache.exists():
        df = pd.read_csv(cache)
        return df, ("cached" if len(df) else "older layout (cached)")
    try:
        rows = parse_pdf(pdf_path)
        df = pd.DataFrame(rows)
        df.insert(0, "date", report_date)
        df["source_file"] = pdf_path.name
        note = "parsed"
    except OlderLayout as e:
        df, note = pd.DataFrame(columns=OUT_COLS), str(e)
    df.to_csv(cache, index=False, lineterminator="\n")  # an empty cache file marks an older-layout PDF
    return df, note


def write_monthly(data, month_dir):
    """One CSV per month. Files whose content did not change are left untouched,
    so only the current month changes on a daily run (keeps git history small)."""
    month_dir.mkdir(parents=True, exist_ok=True)
    changed = 0
    for period, part in data.groupby(data["date"].dt.to_period("M")):
        text = part.assign(date=part["date"].dt.strftime("%Y-%m-%d")) \
                   .to_csv(index=False, lineterminator="\n")
        f = month_dir / f"{period}.csv"
        if not f.exists() or f.read_text(encoding="utf-8") != text:
            f.write_text(text, encoding="utf-8", newline="")
            changed += 1
    print(f"Monthly files: {changed} written in {month_dir}")


# ================================================================ names
def add_standard_names(data):
    """Add section_std / item_std from item_names.csv. The raw section and item are kept
    as printed; names not in the file keep their raw value and are reported."""
    names = pd.read_csv(NAMES_FILE, usecols=["section", "item", "section_std", "item_std"])
    data = data.merge(names, on=["section", "item"], how="left")
    new = data.loc[data["item_std"].isna(), ["section", "item"]].drop_duplicates()
    for _, r in new.iterrows():
        warn(f"new item name not in {NAMES_FILE.name}: {r['section']},{r['item']}")
    data["section_std"] = data["section_std"].fillna(data["section"])
    data["item_std"] = data["item_std"].fillna(data["item"])
    return data


# ================================================================ main
def main():
    ap = argparse.ArgumentParser(description="CBSL Daily Price Report -> Excel (full history)")
    ap.add_argument("--start", help="YYYY-MM-DD (default: first report, Aug 2016)")
    ap.add_argument("--end", help="YYYY-MM-DD (default: latest)")
    ap.add_argument("--out-dir", default="cbsl_output")
    ap.add_argument("--delay", type=float, default=1.0, help="seconds between requests (be polite)")
    ap.add_argument("--refresh-index", action="store_true", help="check the CBSL site for new reports first")
    ap.add_argument("--no-download", action="store_true", help="only parse PDFs already downloaded")
    a = ap.parse_args()

    out_dir = Path(a.out_dir)
    pdf_dir, cache_dir = out_dir / "pdfs", out_dir / "parsed_cache"
    for d in (out_dir, pdf_dir, cache_dir):
        d.mkdir(parents=True, exist_ok=True)

    session = requests.Session()
    proxy = _proxy_from_env()
    if proxy:
        session.proxies.update({"http": proxy, "https": proxy})
        print(f"Using proxy: {proxy}")
    else:
        print("No proxy configured; connecting directly.")

    index = refresh_index(session, a.delay) if a.refresh_index else load_index()
    if index.empty:
        sys.exit(f"No report index. Put {INDEX_FILE.name} next to this script or use --refresh-index.")
    if a.refresh_index and (dt.date.today() - index["date"].max()).days > STALE_DAYS:
        warn(f"no new report listed on the CBSL site since {index['date'].max()} "
             f"(more than {STALE_DAYS} days)")
    if a.start:
        index = index[index["date"] >= dt.date.fromisoformat(a.start)]
    if a.end:
        index = index[index["date"] <= dt.date.fromisoformat(a.end)]
    # Sinhala ("...s.pdf") and draft ("BM") versions are skipped when an English one exists
    index = index[~index["file"].str.contains(r"s\.pdf$|BM", regex=True) |
                  ~index["date"].duplicated(keep=False)]
    print(f"{len(index)} reports from {index['date'].min()} to {index['date'].max()}")

    dl_status = {} if a.no_download else download_all(index, pdf_dir, cache_dir, a.delay, session)

    frames, log = [], []
    for i, (_, r) in enumerate(index.sort_values("date").iterrows(), 1):
        path = pdf_dir / local_name(r)
        entry = {"date": r["date"], "file": r["file"], "download": dl_status.get(r["file"], "have")}
        if not path.exists() and not cache_path(cache_dir, r).exists():
            entry.update(download=dl_status.get(r["file"], "missing"), parsed_rows=0)
            log.append(entry)
            continue
        try:
            df, note = parse_with_cache(path, r["date"], cache_dir)
            frames.append(df)
            entry.update(parsed_rows=len(df), note=note)
            if not note.startswith(("cached", "older layout (cached)")) and r["date"] >= FIRST_2PAGE_REPORT:
                if len(df) == 0:
                    warn(f"the {r['date']} report gave no rows ({note}); check its PDF: {r['file']}")
                elif len(df) < MIN_ROWS:
                    warn(f"the {r['date']} report gave only {len(df)} rows; check its PDF: {r['file']}")
        except Exception as e:
            entry.update(parsed_rows=0, note=f"error: {e}")
            warn(f"could not parse the {r['date']} report ({r['file']}): {e}")
        log.append(entry)
        if i % 50 == 0:
            print(f"parsed {i}/{len(index)}")

    data = pd.concat([f for f in frames if len(f)], ignore_index=True) if frames else pd.DataFrame()
    log_df = pd.DataFrame(log)
    if data.empty:
        log_df.to_csv(out_dir / "log.csv", index=False)
        sys.exit("No data extracted. See log.csv.")

    data["date"] = pd.to_datetime(data["date"])
    # if a date has two files (re-issued report), keep the later file
    data = data.sort_values(["date", "source_file"]) \
               .drop_duplicates(["date", "section", "item", "price_type", "market"], keep="last")
    data = add_standard_names(data)
    data = data.sort_values(["date", "section_std", "item_std", "price_type", "market"])
    data["change"] = data["price"] - data["prev_price"]
    data["change_pct"] = (data["change"] / data["prev_price"] * 100).round(2)
    data = data[["date", "section", "item", "section_std", "item_std"] + OUT_COLS[3:]
                + ["change", "change_pct"]]

    wide = data.assign(col=data["item_std"] + " | " + data["price_type"] + " | " + data["market"]) \
               .pivot_table(index="date", columns="col", values="price", aggfunc="first")

    data.to_csv(out_dir / "cbsl_prices.csv", index=False)
    write_monthly(data, out_dir / "monthly")
    xlsx = out_dir / "cbsl_prices.xlsx"
    # xlsxwriter writes this file about twice as fast as openpyxl (about 30 s instead of 60 s)
    with pd.ExcelWriter(xlsx, engine="xlsxwriter") as xw:
        data.to_excel(xw, sheet_name="prices", index=False)
        wide.to_excel(xw, sheet_name="wide")
        log_df.to_excel(xw, sheet_name="log", index=False)
        for name, frame in (("prices", data), ("wide", wide.reset_index()), ("log", log_df)):
            ws = xw.sheets[name]
            ws.freeze_panes(1, 1 if name == "wide" else 0)
            for i, col in enumerate(frame.columns[:60]):
                sample = frame[col].head(200).astype(str).str.len().max()
                ws.set_column(i, i, min(max(10, len(str(col)) + 2, (sample or 0) + 2), 40))
        xw.sheets["prices"].autofilter(0, 0, len(data), len(data.columns) - 1)

    older = (log_df["note"].astype(str).str.startswith("older")).sum() if "note" in log_df else 0
    print(f"\nDone: {len(data):,} price rows from {data['date'].nunique()} reports "
          f"({data['date'].min():%Y-%m-%d} to {data['date'].max():%Y-%m-%d})")
    print(f"Older-layout PDFs kept but not parsed: {older}")
    print(f"Excel: {xlsx}\nCSV:   {out_dir / 'cbsl_prices.csv'}")


if __name__ == "__main__":
    main()