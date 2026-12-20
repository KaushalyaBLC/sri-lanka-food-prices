# Changelog

Changes to the dataset's columns, names and processing, and to the code. New daily data
is not listed here: each data commit says which reports it adds.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Dates are
the date of the change. Fixed copies of the data are on the monthly snapshot releases
(`data-YYYY-MM`).

## 2026-12-20

### Added
- Alert email when the workflow fails at any step or the scraper raises a warning
  (`scripts/notify_email.py`); normal runs send nothing. Configured with repository
  secrets; see MAINTAINING.md.
- Scraper warnings for: download failures of recent reports, new reports giving no or
  very few rows, parse errors, new item names, and no new report for more than 7 days.
- Columns `section_std` and `item_std`: one standard section and name per product for
  the whole period (58 printed names become 43 products). The raw `section` and `item`
  columns are unchanged. The mapping is in `item_names.csv`.
- A warning in the run log, and on the GitHub Actions run page, when a report uses an
  item name that is not in `item_names.csv`.
- Monthly snapshot releases (`data-YYYY-MM`) that are never changed, for reproducible
  work.
- Documentation: `DATA.md` (data card with methodology, glossary and known issues),
  `CITATION.cff`, `CONTRIBUTING.md`, `MAINTAINING.md`, issue forms, `datapackage.json`.
- `LICENSE` (MIT, for the code).

### Changed
- The workflow runs Monday to Friday and first checks, without installing anything,
  whether there is a new report (`scripts/check_new_reports.py`); if not, it stops after
  a few seconds. "Run workflow" has an option to rebuild anyway.
- The Excel file is written with XlsxWriter instead of openpyxl: about twice as fast and
  a smaller file. `openpyxl` is no longer a dependency.
- Column order: `section_std` and `item_std` follow `item`. Rows are sorted by date,
  `section_std`, `item_std`, price type and market.
- The `wide` sheet of the Excel file uses `item_std`, so each product is one column for
  the whole period.
- Dependencies are pinned to exact versions in `requirements.txt`.

## 2026-12-10

### Added
- First version: scraper for the CBSL Daily Price Report (reports from 28 July 2020),
  parsed-report cache, monthly CSV files, and a daily GitHub Actions workflow that
  commits new data and publishes the full CSV and Excel files on the `data-latest`
  release.

### Fixed
- A PDF is now written to a temporary file and renamed when complete, so a failed write
  (for example a full disk) cannot leave a truncated PDF behind.
- Reports whose PDF no longer exists on the CBSL site (HTTP 404) are recorded in
  `cbsl_output/not_found.txt` and not requested again.
