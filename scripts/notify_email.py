"""
Email a short summary after a data update (run by the GitHub Actions workflow).

Settings come from environment variables (GitHub secrets in the workflow):
    SMTP_HOST, SMTP_PORT (default 587), SMTP_USER, SMTP_PASS, MAIL_TO (comma-separated),
    MAIL_FROM (optional, default SMTP_USER)
and from the workflow:
    NEW_REPORTS, NEW_ROWS, LAST_DATE, RUN_URL

If SMTP_HOST, SMTP_USER, SMTP_PASS or MAIL_TO is missing, nothing is sent and the
script exits successfully, so forks and local runs work without email settings.

    python scripts/notify_email.py --log scrape.log            # send
    python scripts/notify_email.py --log scrape.log --dry-run  # print the email instead
"""
import argparse
import os
import smtplib
import ssl
import sys
from email.message import EmailMessage
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "cbsl_output" / "cbsl_prices.csv"


def warnings_from_log(log_path):
    if not log_path or not Path(log_path).exists():
        return []
    lines = Path(log_path).read_text(encoding="utf-8", errors="replace").splitlines()
    out = []
    for i, line in enumerate(lines):
        if line.startswith("WARNING"):
            out.append(line)
            # the scraper lists the names on the indented lines that follow
            out += [l.strip() for l in lines[i + 1:] if l.startswith("    ")][:20]
    return out


def biggest_moves(n=5):
    """Largest retail price changes on the latest report day (median across markets)."""
    df = pd.read_csv(CSV, usecols=["date", "item_std", "price_type", "prev_price", "price"])
    last = df["date"].max()
    d = df[(df["date"] == last) & (df["price_type"] == "Retail")].dropna(subset=["price", "prev_price"])
    g = d.groupby("item_std")[["prev_price", "price"]].median()
    g = g[g["prev_price"] > 0]
    g["pct"] = (g["price"] / g["prev_price"] - 1) * 100
    g = g[g["pct"] != 0].sort_values("pct")
    fmt = lambda r: f"  {r.Index:<22} Rs {r.prev_price:>8,.0f} -> {r.price:>8,.0f}  ({r.pct:+.1f}%)"
    up = [fmt(r) for r in g.tail(n)[::-1].itertuples() if r.pct > 0]
    down = [fmt(r) for r in g.head(n).itertuples() if r.pct < 0]
    return last, up, down


def build_message(log_path):
    env = os.environ
    new_reports = env.get("NEW_REPORTS", "?")
    last_date = env.get("LAST_DATE", "?")
    warns = warnings_from_log(log_path)

    subject = f"CBSL prices: {new_reports} new report(s), data up to {last_date}"
    if warns:
        subject = "[Action needed] " + subject

    body = [
        f"The daily update added {new_reports} report(s) and {env.get('NEW_ROWS', '?')} rows.",
        f"Latest report date: {last_date}",
        "",
    ]
    if warns:
        body += ["WARNINGS (see MAINTAINING.md):", *[f"  {w}" for w in warns], ""]
    try:
        last, up, down = biggest_moves()
        body += [f"Biggest retail price changes on {last} (median across markets):"]
        body += ["Up:", *(up or ["  none"]), "Down:", *(down or ["  none"]), ""]
    except Exception as e:  # the summary must not stop the email
        body += [f"(Price summary unavailable: {e})", ""]
    if env.get("RUN_URL"):
        body += [f"Workflow run: {env['RUN_URL']}"]

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = env.get("MAIL_FROM") or env.get("SMTP_USER", "")
    msg["To"] = env.get("MAIL_TO", "")
    msg.set_content("\n".join(body))
    return msg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", help="scraper output, to include its warnings")
    ap.add_argument("--dry-run", action="store_true", help="print the email instead of sending")
    a = ap.parse_args()

    msg = build_message(a.log)
    if a.dry_run:
        print(msg)
        return 0

    host, user, pw, to = (os.environ.get(k) for k in ("SMTP_HOST", "SMTP_USER", "SMTP_PASS", "MAIL_TO"))
    if not (host and user and pw and to):
        print("Email settings not configured (SMTP_HOST/SMTP_USER/SMTP_PASS/MAIL_TO); not sending.")
        return 0

    port = int(os.environ.get("SMTP_PORT") or 587)
    ctx = ssl.create_default_context()
    if port == 465:
        server = smtplib.SMTP_SSL(host, port, context=ctx, timeout=30)
    else:
        server = smtplib.SMTP(host, port, timeout=30)
        server.starttls(context=ctx)
    with server:
        try:
            server.login(user, pw)
        except (smtplib.SMTPAuthenticationError, smtplib.SMTPServerDisconnected) as e:
            # Gmail answers a wrong password with 535 and often closes the connection at
            # once, which smtplib reports as a disconnect
            sys.exit(f"SMTP login rejected for {host}: check SMTP_USER and SMTP_PASS "
                     f"(for Gmail, the app password may be revoked). ({type(e).__name__})")
        server.send_message(msg, to_addrs=[t.strip() for t in to.split(",") if t.strip()])
    print(f"Email sent to {len(to.split(','))} recipient(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
