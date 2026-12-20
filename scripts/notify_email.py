"""
Email an alert when the data pipeline fails or the scraper raises a warning.

Successful runs without warnings send nothing. Uses only the Python standard library,
so it can still send when installing the dependencies was what failed.

Settings come from environment variables (GitHub secrets in the workflow), or from a
file given with --env-file:
    SMTP_HOST, SMTP_PORT (default 587), SMTP_USER, SMTP_PASS, MAIL_TO (comma-separated),
    MAIL_FROM (optional, default SMTP_USER), RUN_URL (optional link to the run)

If SMTP_HOST, SMTP_USER, SMTP_PASS or MAIL_TO is missing, nothing is sent and the
script exits successfully.

    python scripts/notify_email.py --status failure --log scrape.log
    python scripts/notify_email.py --status success --log scrape.log   # sends only if the log has warnings
    python scripts/notify_email.py --status failure --log scrape.log --dry-run
"""
import argparse
import os
import smtplib
import ssl
import sys
from email.message import EmailMessage
from pathlib import Path

LOG_TAIL_LINES = 40


def read_env_file(path):
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def build_message(status, log_path, where):
    lines = []
    if log_path and Path(log_path).exists():
        lines = Path(log_path).read_text(encoding="utf-8", errors="replace").splitlines()
    warnings = [l[len("WARNING: "):] for l in lines if l.startswith("WARNING: ")]
    failed = status != "success"
    if not failed and not warnings:
        return None

    what = "FAILED" if failed else f"{len(warnings)} warning(s)"
    msg = EmailMessage()
    msg["Subject"] = f"[CBSL prices] Pipeline {what}"
    msg["From"] = os.environ.get("MAIL_FROM") or os.environ.get("SMTP_USER", "")
    msg["To"] = os.environ.get("MAIL_TO", "")

    body = [f"The CBSL price data pipeline ({where}) "
            + ("failed." if failed else "finished with warnings."), ""]
    if warnings:
        body += ["Warnings:", *[f"  - {w}" for w in warnings], ""]
    if failed:
        body += [f"Last {LOG_TAIL_LINES} lines of the scraper output:" if lines
                 else "The scraper produced no output (the run failed before or while starting it).", ""]
        body += [f"  {l}" for l in lines[-LOG_TAIL_LINES:]] + [""]
    if os.environ.get("RUN_URL"):
        body += [f"Run: {os.environ['RUN_URL']}"]
    body += ["What to do: see MAINTAINING.md in the repository."]
    msg.set_content("\n".join(body))
    return msg


def send(msg):
    host, user, pw, to = (os.environ.get(k) for k in ("SMTP_HOST", "SMTP_USER", "SMTP_PASS", "MAIL_TO"))
    if not (host and user and pw and to):
        print("Email settings not configured (SMTP_HOST/SMTP_USER/SMTP_PASS/MAIL_TO); not sending.")
        return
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
    print(f"Alert email sent: {msg['Subject']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--status", default="success", help="success, failure or cancelled")
    ap.add_argument("--log", help="scraper output; its WARNING lines are reported")
    ap.add_argument("--where", default="GitHub Actions", help="where the pipeline ran, for the email text")
    ap.add_argument("--env-file", help="read SMTP settings from this file (local runs)")
    ap.add_argument("--dry-run", action="store_true", help="print the email instead of sending")
    a = ap.parse_args()

    if a.env_file and Path(a.env_file).exists():
        read_env_file(a.env_file)
    msg = build_message(a.status, a.log, a.where)
    if msg is None:
        print("No failure and no warnings: no email.")
    elif a.dry_run:
        print(msg)
    else:
        send(msg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
