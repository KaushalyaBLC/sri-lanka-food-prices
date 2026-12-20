# Sri Lanka Daily Food Prices (CBSL Daily Price Report)

[![Update CBSL price data](https://github.com/KaushalyaBLC/sri-lanka-food-prices/actions/workflows/update-data.yml/badge.svg)](https://github.com/KaushalyaBLC/sri-lanka-food-prices/actions/workflows/update-data.yml)
[![Last data update](https://img.shields.io/github/last-commit/KaushalyaBLC/sri-lanka-food-prices?label=last%20update)](https://github.com/KaushalyaBLC/sri-lanka-food-prices/commits)
[![Code licence: MIT](https://img.shields.io/badge/code%20licence-MIT-blue.svg)](LICENSE)

Daily wholesale and retail prices of 50+ food items in Sri Lankan markets, extracted from
the Central Bank of Sri Lanka's
[Daily Price Report](https://www.cbsl.gov.lk/en/statistics/economic-indicators/price-report)
PDFs and published as clean CSV and Excel files. A GitHub Actions workflow adds each new
report every weekday evening.

| | |
|---|---|
| **Period** | 28 July 2020 to the latest report (about 240 report days a year) |
| **Size** | about 240,000 price rows from 1,500+ reports |
| **Items** | vegetables, fruit, rice, fish and other staples (onions, potatoes, dhal, sugar, eggs, coconut, dried chilli, sprats) |
| **Markets** | Pettah, Dambulla, Narahenpita, Marandagahamula (rice), Peliyagoda and Negombo (fish) |
| **Prices** | retail and wholesale, for the report day and the previous report day |
| **Updated** | Monday to Friday at 8:00 PM Sri Lanka time (CBSL publishes on weekdays) |

## Get the data

| File | Where | Best for |
|---|---|---|
| `cbsl_prices.csv` | [latest release](../../releases/tag/data-latest) | Python, R, Power BI: one long table |
| `cbsl_prices.xlsx` | [latest release](../../releases/tag/data-latest) | Excel: `prices` (long table), `wide` (one column per standard item, price type and market) and `log` sheets |
| `YYYY-MM.csv` | [`cbsl_output/monthly/`](cbsl_output/monthly) | one month at a time, or following changes in git |
| Monthly snapshots | [releases](../../releases) tagged `data-YYYY-MM` | reproducible work: fixed copies that are never changed |

`data-latest` is replaced whenever new data arrives. If others need to repeat your analysis, use a
monthly snapshot and cite it (see [Citing](#citing)).

```python
import pandas as pd

REPO = "KaushalyaBLC/sri-lanka-food-prices"   # this repository
url = f"https://github.com/{REPO}/releases/download/data-latest/cbsl_prices.csv"
df = pd.read_csv(url, parse_dates=["date"])

# Example: retail price of carrot in Pettah (use item_std to follow an item over time)
carrot = df.query("item_std == 'Carrot' and price_type == 'Retail' and market == 'Pettah'")
```

## Columns

| Column | Type | Meaning |
|---|---|---|
| `date` | date | report date (YYYY-MM-DD) |
| `section` | text | section as printed in the report: `Vegetables`, `Fruits`, `Rice`, `Fish` or `Other` |
| `item` | text | commodity name exactly as printed in the report |
| `section_std` | text | standard section (corrects items CBSL listed in the wrong section) |
| `item_std` | text | standard item name: the same product has the same name in every year (see [item names](DATA.md#item-names-and-renames)) |
| `unit` | text | `Rs./kg`, `Rs./Each`, `Rs./Nut` or `Rs./Ltr` |
| `price_type` | text | `Retail` or `Wholesale` |
| `market` | text | market the price is for |
| `prev_price` | number | price on the previous report day, as printed in this report (Rs.) |
| `price` | number | price on this report day (Rs.); empty if the market did not report |
| `source_file` | text | the CBSL PDF the row came from |
| `change` | number | `price - prev_price` |
| `change_pct` | number | `change` as a percentage of `prev_price` |

One row is one item, price type and market on one report day. There are no duplicate
rows for the same date, `item_std`, price type and market.

**Use `item_std` and `section_std` for analysis.** CBSL has renamed several items over the
years (for example `Dhal` became `Red Dhal`), so the raw `item` column has 58 names for 43
products. `item` and `section` are kept as printed so every row can be traced back to its
report. A few values are misread from the PDFs: see [DATA.md](DATA.md#known-issues).
Local names such as Balaya, Kelawalla or Kekulu are explained in the
[glossary](DATA.md#glossary-of-local-names).

## How it works

1. `cbsl_price_scraper.py --refresh-index` reads the CBSL report listing and adds new
   reports to `cbsl_report_index.tsv`.
2. It downloads only new PDFs and extracts the "Wholesale and Retail Prices: Selected
   Food Commodities" table with [pdfplumber](https://github.com/jsvine/pdfplumber).
3. Each report's rows are kept in `cbsl_output/parsed_cache/`, so a report is never
   downloaded or parsed twice and the PDFs do not need to be kept.
4. It rebuilds the full table, adds the standard names from
   [`item_names.csv`](item_names.csv), and writes the monthly files and the CSV and Excel
   files. A name that is not in `item_names.csv` (a new CBSL rename) keeps its printed name
   and is reported in the run log.
5. The workflow [`update-data.yml`](.github/workflows/update-data.yml) first checks,
   in about 2 seconds and without installing anything, whether CBSL has published a new
   report. If not, it stops there. Otherwise it runs the scraper, commits the new
   data and uploads the full files to the
   [`data-latest`](../../releases/tag/data-latest) release. It can also be run by hand
   from the **Actions** tab. If a step fails or the scraper raises a warning, it sends an
   alert email: see [MAINTAINING.md](MAINTAINING.md#alert-emails).

### Repository layout

```
cbsl_price_scraper.py         scraper and parser
cbsl_report_index.tsv         list of all reports: date and PDF file name
item_names.csv                printed item names -> standard names
cbsl_output/
  parsed_cache/               one CSV per report (the scraper's cache)
  monthly/YYYY-MM.csv         the dataset, one file per month
  not_found.txt               reports listed by CBSL whose PDF no longer exists (skipped)
.github/workflows/            daily update workflow
datapackage.json              machine-readable description of the files and columns
scripts/check_new_reports.py  quick check for new reports, before anything is installed
scripts/notify_email.py       alert email when the update fails or warns
DATA.md                       data card: methodology, coverage, names, known issues
CHANGELOG.md                  changes to columns, names and processing
CONTRIBUTING.md               reporting errors, adding item names, changing the code
MAINTAINING.md                what to do when the daily update fails
```

### Run it yourself

```bash
pip install -r requirements.txt
python cbsl_price_scraper.py --refresh-index          # fetch new reports and rebuild
python cbsl_price_scraper.py --start 2024-01-01       # only part of the history
python cbsl_price_scraper.py --no-download            # rebuild from what is already here
```

Output goes to `cbsl_output/` (`--out-dir` to change it). The scraper waits 1 second
between requests (`--delay`).

## Citing

Use the **Cite this repository** button on GitHub (from [`CITATION.cff`](CITATION.cff)),
name the snapshot release you used, and credit the Central Bank of Sri Lanka as the
source of the data.

## Contributing

Found a wrong value or a new item name? Open an issue with the matching form. See
[CONTRIBUTING.md](CONTRIBUTING.md).

## Data source, licence and disclaimer

- **Source:** Central Bank of Sri Lanka, Daily Price Reports,
  <https://www.cbsl.gov.lk/en/statistics/economic-indicators/price-report>.
  Please credit the Central Bank of Sri Lanka when you use this data.
- **Data:** the prices are CBSL's. This project adds no restrictions of its own to the
  data, but it cannot grant rights it does not hold: you are responsible for complying
  with CBSL's terms of use, and commercial use may require CBSL's permission.
- **Code:** [MIT licence](LICENSE).
- **Disclaimer:** this is an independent project, not affiliated with or endorsed by the
  Central Bank of Sri Lanka. The data is extracted automatically and may contain errors;
  check the original reports before relying on a figure. Provided as is, without warranty.
