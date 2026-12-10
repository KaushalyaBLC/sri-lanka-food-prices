# Sri Lanka Daily Food Prices (CBSL)

Wholesale and retail prices of about 50 food items (vegetables, rice, fish, fruit,
onions, potatoes, dhal, sugar, eggs, coconut and more) in Sri Lankan markets, taken from
the Central Bank of Sri Lanka's
[Daily Price Report](https://www.cbsl.gov.lk/en/statistics/economic-indicators/price-report).
The dataset updates itself every day through GitHub Actions.

**Coverage:** 28 July 2020 to today, about 240 report days a year.
**Markets:** Pettah, Dambulla, Narahenpita, Negombo, Peliyagoda, Marandagahamula.

## Get the data

| What | Where |
|---|---|
| Full dataset, one file (CSV or Excel) | [Latest release](../../releases/tag/data-latest) |
| By month | [`cbsl_output/monthly/`](cbsl_output/monthly) (`YYYY-MM.csv`) |

```python
import pandas as pd
url = "https://github.com/<user>/<repo>/releases/download/data-latest/cbsl_prices.csv"
df = pd.read_csv(url, parse_dates=["date"])
```

## Columns

| Column | Meaning |
|---|---|
| `date` | report date |
| `section` | Vegetables, Fruits, Rice, Fish or Other |
| `item`, `unit` | commodity and price unit (`Rs./kg`, `Rs./Each`, `Rs./Nut`, `Rs./Ltr`) |
| `price_type` | `Retail` or `Wholesale` |
| `market` | market the price is for |
| `prev_price`, `price` | price on the previous report day and on this day (Rs.) |
| `change`, `change_pct` | `price - prev_price`, and the same as a percentage |
| `source_file` | the CBSL PDF the row came from |

### Known issues
- The names in the reports are used as printed, so a few items appear under more than
  one spelling, for example `Red Onion (lmp)` and `Red Onion (Imp)`, or `Kekulu Red` and
  `Kekulu (Red)`. Merge them before analysing an item over time.
- A small number of values are misread from the PDF (for example Linna, retail, Negombo
  on 2026-01-13 reads Rs. 12,220). Check extreme values before relying on them.
- Reports from August 2016 to June 2020 use an older layout that is not parsed yet.

## How it works

`cbsl_price_scraper.py` reads the list of reports from the CBSL website, downloads
new PDFs, extracts the "Wholesale and Retail Prices: Selected Food Commodities" table with
`pdfplumber`, and keeps each report's result in `cbsl_output/parsed_cache/`, so old reports
are never downloaded or parsed again.

The workflow [`.github/workflows/update-data.yml`](.github/workflows/update-data.yml) runs
it every day at 8:00 PM Sri Lanka time, commits any new data and refreshes the release
files. It can also be started by hand from the **Actions** tab.

Run it yourself:

```bash
pip install -r requirements.txt
python cbsl_price_scraper.py --refresh-index
```

## Source and licence

Data: Central Bank of Sri Lanka, Daily Price Reports. This project is not affiliated
with the CBSL; check the original reports for official figures.
