# Sri Lanka Daily Food Prices (CBSL Daily Price Report)

Daily wholesale and retail prices of 50+ food items in Sri Lankan markets, extracted from
the Central Bank of Sri Lanka's
[Daily Price Report](https://www.cbsl.gov.lk/en/statistics/economic-indicators/price-report)
PDFs and published as clean CSV and Excel files. A GitHub Actions workflow adds each new
report every evening.

| | |
|---|---|
| **Period** | 28 July 2020 to the latest report (about 240 report days a year) |
| **Size** | about 240,000 price rows from 1,500+ reports |
| **Items** | vegetables, fruit, rice, fish and other staples (onions, potatoes, dhal, sugar, eggs, coconut, dried chilli, sprats) |
| **Markets** | Pettah, Dambulla, Narahenpita, Marandagahamula (rice), Peliyagoda and Negombo (fish) |
| **Prices** | retail and wholesale, for the report day and the previous report day |
| **Updated** | every day at 8:00 PM Sri Lanka time |

## Get the data

| File | Where | Best for |
|---|---|---|
| `cbsl_prices.csv` | [latest release](../../releases/tag/data-latest) | Python, R, Power BI: one long table |
| `cbsl_prices.xlsx` | [latest release](../../releases/tag/data-latest) | Excel: `prices` (long table), `wide` (one column per item, price type and market) and `log` sheets |
| `YYYY-MM.csv` | [`cbsl_output/monthly/`](cbsl_output/monthly) | one month at a time, or following changes in git |

```python
import pandas as pd

REPO = "KaushalyaBLC/REPO_NAME"   # this repository
url = f"https://github.com/{REPO}/releases/download/data-latest/cbsl_prices.csv"
df = pd.read_csv(url, parse_dates=["date"])

# Example: retail price of carrot in Pettah
carrot = df.query("item == 'Carrot' and price_type == 'Retail' and market == 'Pettah'")
```

## Columns

| Column | Type | Meaning |
|---|---|---|
| `date` | date | report date (YYYY-MM-DD) |
| `section` | text | `Vegetables`, `Fruits`, `Rice`, `Fish` or `Other` |
| `item` | text | commodity name as printed in the report (see [name changes](DATA.md#item-names-and-renames)) |
| `unit` | text | `Rs./kg`, `Rs./Each`, `Rs./Nut` or `Rs./Ltr` |
| `price_type` | text | `Retail` or `Wholesale` |
| `market` | text | market the price is for |
| `prev_price` | number | price on the previous report day, as printed in this report (Rs.) |
| `price` | number | price on this report day (Rs.); empty if the market did not report |
| `source_file` | text | the CBSL PDF the row came from |
| `change` | number | `price - prev_price` |
| `change_pct` | number | `change` as a percentage of `prev_price` |

One row is one item, price type and market on one report day. There are no duplicate
rows for the same date, item, price type and market.

**Before analysing an item over time, read [DATA.md](DATA.md).** CBSL has renamed several
items over the years (for example `Dhal` became `Red Dhal`), so one product can appear
under more than one name, and a few values are misread from the PDFs.

## How it works

1. `cbsl_price_scraper.py --refresh-index` reads the CBSL report listing and adds new
   reports to `cbsl_report_index.tsv`.
2. It downloads only new PDFs and extracts the "Wholesale and Retail Prices: Selected
   Food Commodities" table with [pdfplumber](https://github.com/jsvine/pdfplumber).
3. Each report's rows are kept in `cbsl_output/parsed_cache/`, so a report is never
   downloaded or parsed twice and the PDFs do not need to be kept.
4. It rebuilds the full table and writes the monthly files and the CSV and Excel files.
5. The workflow [`update-data.yml`](.github/workflows/update-data.yml) commits any new
   data and uploads the full files to the
   [`data-latest`](../../releases/tag/data-latest) release. It can also be run by hand
   from the **Actions** tab.

### Repository layout

```
cbsl_price_scraper.py         scraper and parser
cbsl_report_index.tsv         list of all reports: date and PDF file name
cbsl_output/
  parsed_cache/               one CSV per report (the scraper's cache)
  monthly/YYYY-MM.csv         the dataset, one file per month
  not_found.txt               reports listed by CBSL whose PDF no longer exists (skipped)
.github/workflows/            daily update workflow
DATA.md                       data card: coverage, item names, known issues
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
