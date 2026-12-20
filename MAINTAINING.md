# Maintaining

What to do when something goes wrong with the daily update. For how the pipeline works,
see [DATA.md](DATA.md#methodology) and the README.

## Where to look

- **Actions tab > Update CBSL price data:** each run's log. A failed run is marked red,
  and GitHub emails the repository owner.
- **Run summary page:** warnings, such as new item names, are shown at the top.
- **Commit history:** each data commit says which report date it brought the data up to.

## Alert emails

The workflow emails only when something needs attention: when **any step fails**, or when
the scraper raises a **warning**. A normal run sends nothing. The scraper warns when:

- a report from the last 14 days cannot be downloaded;
- a newly parsed report gives no rows or fewer than 25 (layout change, scanned PDF);
- a report cannot be parsed at all;
- a report uses an item name that is not in `item_names.csv`;
- the CBSL site has listed no new report for more than 7 days.

Warnings also appear at the top of the run's summary page. GitHub's own notification
email for failed runs (Settings > Notifications > Actions) comes in addition to this one.

The email is sent by [`scripts/notify_email.py`](scripts/notify_email.py) and needs these
**repository secrets** (Settings > Secrets and variables > Actions). Without them the step
skips sending and the run still succeeds.

| Secret | Example | Notes |
|---|---|---|
| `SMTP_HOST` | `smtp.gmail.com` | |
| `SMTP_PORT` | `587` | optional, default 587 (STARTTLS); use 465 for SSL |
| `SMTP_USER` | the sending account | |
| `SMTP_PASS` | an app password | for Gmail, create an app password used only for this repository |
| `MAIL_TO` | one address, or several separated by commas | |
| `MAIL_FROM` | `CBSL prices <account@gmail.com>` | optional, default `SMTP_USER` |

With the GitHub CLI: `gh secret set SMTP_PASS` (it asks for the value, so it is not saved
in your shell history). To preview an alert without sending:
`python scripts/notify_email.py --status failure --log scrape.log --dry-run`.

## Common situations

| Situation | What it looks like | What to do |
|---|---|---|
| No report today | Run succeeds in a few seconds; "Check for new reports" shows `has_work=false` and the other steps are skipped | Nothing. There is no report on public holidays. To rebuild anyway, use **Run workflow** with "Rebuild even if there is no new report". |
| CBSL site down or slow | Run fails in "Fetch new reports" with a connection or HTTP error | Nothing if it happens once; the next run picks up the missing reports. If it lasts several days, check the site in a browser. |
| CBSL blocks GitHub's servers | Run fails with HTTP 403 every day while the site works in a browser | Do not try to get around the block. Run the scraper from your own computer and push the data, or contact CBSL. |
| New item name | Warning "New item name" on the run summary | Add the name to `item_names.csv` (see [CONTRIBUTING.md](CONTRIBUTING.md#add-or-correct-an-item-name)). |
| CBSL changes the report layout | Runs succeed but the latest report date stops moving, or new reports give far fewer rows | Download a new report, compare it with an older one, and update `parse_pdf` in `cbsl_price_scraper.py`. Then delete the cache files of the affected reports and run the scraper to re-parse them. |
| A wrong value is reported | Issue with the Data error form | Check the PDF. If the parser misread it, fix the parser and re-parse (see above); otherwise list it under Known issues in DATA.md. |
| Workflow stopped running | No runs for 60 days | GitHub disables scheduled workflows in repositories with no activity for 60 days. Re-enable it on the Actions tab. |

## Re-parsing reports

The PDFs are not stored in the repository. To re-parse reports after a parser change:

```bash
# example: re-parse all reports from 2026
rm cbsl_output/parsed_cache/2026-*.csv
python cbsl_price_scraper.py          # downloads and parses reports with no cached result
git diff --stat cbsl_output/monthly    # check what changed before committing
```

Record the change in [CHANGELOG.md](CHANGELOG.md).

## Releases

- `data-latest` is replaced on every run with new data.
- `data-YYYY-MM` snapshots are created on the first run of each month with new data and
  are never changed. Do not delete or edit them: people may have cited them.

## Size

Each report adds about 17 KB to `parsed_cache/` and changes the current month's file
(up to about 450 KB). Git keeps a compressed copy of each version, so the repository grows
by roughly 20 to 30 MB a year. The full CSV and Excel files are only
on releases, never committed.
