# Data card: Sri Lanka Daily Food Prices (CBSL)

Details about what the dataset contains, how it was made and its known limitations.
For how to download and use it, see the [README](README.md).

## Source

The Central Bank of Sri Lanka (CBSL) publishes a *Daily Price Report* as a PDF on each
working day: <https://www.cbsl.gov.lk/en/statistics/economic-indicators/price-report>.
This dataset is the report's table "Wholesale and Retail Prices: Selected Food
Commodities", copied into rows. Nothing is estimated or filled in: every value is a
number printed in a report.

Each report gives two prices per item and market: the price on the report day and on the
previous report day. They are the `price` and `prev_price` columns. Footnotes in the
reports say that prices are retail prices unless otherwise noted.

## Coverage

| | |
|---|---|
| First report | 28 July 2020 |
| Report days | about 107 in 2020 (from late July), then 234 to 242 a year |
| Missing values | about 3% of `price` and 4% of `prev_price` are empty |
| Gaps | weekends and public holidays have no report; no gap is longer than a week |

A missing `price` means the market did not report that item that day, for example
because it was closed. The report then says so in a note.

### Not included yet

The CBSL listing goes back to August 2016, but reports from **August 2016 to June 2020**
use older 4 to 6 page layouts that the parser does not read yet. They are listed in
`cbsl_report_index.tsv`. 43 reports in the listing have no PDF on the CBSL site
(`cbsl_output/not_found.txt`).

## Markets

The markets depend on the section:

| Section | Retail | Wholesale |
|---|---|---|
| Vegetables, Fruits, Other | Pettah, Dambulla, Narahenpita | Pettah, Dambulla |
| Rice | Pettah, Dambulla, Narahenpita | Pettah, Marandagahamula |
| Fish | Narahenpita, Negombo, Peliyagoda | Negombo, Peliyagoda |

## Items

| Section | Items (current names) | Unit |
|---|---|---|
| Vegetables | Beans, Brinjal, Cabbage, Carrot, Green Chilli, Lime, Pumpkin, Snake gourd, Tomato | Rs./kg |
| Fruits | Banana (Sour), Papaw, Pineapple | Rs./kg |
| Fruits | Apple (Imp), Orange (Imp) | Rs./Each |
| Rice | Kekulu (Red), Kekulu (White), Nadu, Samba, Ponni Samba (Imp); Kekulu (White) (Imp) and Nadu (Imp) to Dec 2025 | Rs./kg |
| Fish | Balaya, Hurulla, Kelawalla, Linna (from Sep 2021), Paraw, Salaya, Thalapath | Rs./kg |
| Other | Big Onion (Imp), Big Onion (Local), Red Onion (Imp), Red Onion (Local), Potato (Imp), Potato (Local), Red Dhal, Dried Chilli (Imp), Katta (Imp), Sprat (Imp), Sugar (White) | Rs./kg |
| Other | Egg (White) | Rs./Each |
| Other | Coconut (Avg.) | Rs./Nut |
| Other | Coconut oil | Rs./Ltr |

"(Imp)" means imported. "(Avg.)" is CBSL's average price of a coconut.

### Glossary of local names

| Name | English | Notes |
|---|---|---|
| Balaya | skipjack tuna | |
| Kelawalla | yellowfin tuna | |
| Thalapath | Indo-Pacific sailfish (*Istiophorus platypterus*) | |
| Paraw | trevally, jacks (*Carangoides* species) | a group of fish, not one species |
| Salaya | sardinella (small sardine) | exact species not confirmed |
| Hurulla | trenched sardine (*Amblygaster sirm*) | sometimes sold as "herring" |
| Linna | (no confirmed English name) | |
| Katta | double-spotted queenfish (*Scomberoides lysan*), sold dried | in the Other section with dried fish; "(Imp)" = imported |
| Sprat | small dried fish (sprats) | |
| Nadu | long-grain rice | |
| Samba | short-grain rice | Ponni Samba is an imported variety |
| Kekulu | raw (not parboiled) rice | Red or White by colour of the grain |
| Papaw | papaya | |
| Banana (Sour) | sour banana (*ambul*) | |
| Big Onion | onion | |
| Red Onion | shallot-type small red onion | |
| Dhal / Red Dhal | red lentils | |
| Snake gourd | snake gourd | a long green gourd |
| Brinjal | eggplant, aubergine | |

Local names vary between regions and sellers; the English names are a guide, not CBSL
definitions.

## Item names and renames

CBSL has renamed items over the years, so the printed name in `item` changes. The
`item_std` and `section_std` columns give every product one name and section for the
whole period: 58 printed names become 43 standard items. The mapping is in
[`item_names.csv`](item_names.csv) (`section`, `item` as printed → `section_std`,
`item_std`, with a note). These are the names that are changed:

| Name in the data | Used | Current name |
|---|---|---|
| `Red Onion (lmp)` (lower-case L) | Jul 2020 to 4 Nov 2026 | `Red Onion (Imp)` |
| `Red Onion (local)` | Jul to Sep 2020 | `Red Onion (Local)` |
| `Big Onion (local)` | Jul to Sep 2020 | `Big Onion (Local)` |
| `Potato (local)` | Jul to Sep 2020 | `Potato (Local)` |
| `Kekulu Red`, `Kekulu White` | Jul to Sep 2020 | `Kekulu (Red)`, `Kekulu (White)` |
| `Coconut` | Jul to Sep 2020 | `Coconut (Avg.)` |
| `Egg` | Jul to Sep 2020 | `Egg (White)` |
| `Sugar` | Jul to Sep 2020 | `Sugar (White)` |
| `Dried Chillie (Imp)` | Jul to Oct 2020 | `Dried Chilli (Imp)` |
| `Dhal (Small)`, then `Dhal` | Jul 2020 to Dec 2022 | `Red Dhal` |
| `Red Dhal1` | 15 Dec 2022 only | `Red Dhal` |
| `Green Chillie`, then `Green Chilli` in section Other | Jul to Dec 2020 | `Green Chilli` (Vegetables) |
| `Lime` in section Other | Jul to Dec 2020 | `Lime` (Vegetables) |
| `Katta` | Jul 2020 to 22 Dec 2023 | `Katta (Imp)`: the price is the same on both sides of the change |
| `Apple (Imp)`, `Orange (Imp)`, `Pineapple` in section Other | 7 and 8 Jan 2021 | same names, section Fruits |

**Not merged:** `Sprat` (to Mar 2022) and `Sprat (Imp)` (from Nov 2021) are different
products. Both were reported from November 2021 to March 2022 at very different prices
(about Rs. 750 and Rs. 1,700 a kg retail at Pettah). The same applies to
`Kekulu (White)` / `Kekulu (White) (Imp)` and `Nadu` / `Nadu (Imp)`.

When a report uses a name that is not in `item_names.csv`, the row keeps its printed
name in `item_std` and the run log shows a warning, so the new name can be added.

## Methodology

How each report becomes rows (`cbsl_price_scraper.py`):

1. **Finding reports.** The scraper reads the CBSL listing page, newest first, and records
   each report's date (from its title) and PDF file name in `cbsl_report_index.tsv`. File
   names are taken from the listing, not guessed: CBSL has used more than 50 naming styles.
2. **Choosing a file per day.** Sinhala (`...s.pdf`) and draft (`BM`) versions are skipped
   when an English version exists. When a day has two files, the later file is used.
3. **Downloading.** A file is kept only if the server answers HTTP 200 and the content is
   a PDF. Files the site answers 404 for are listed in `cbsl_output/not_found.txt`.
4. **Checking the layout.** Only 2-page reports (from 28 July 2020) are read. The table
   is on page 2. The parser looks for a header row with the word "Today" five times (one
   per market pair) and a "Unit" column; if either is missing, the report is recorded as
   an older layout and not read.
5. **Rebuilding the table.** The PDFs are exported from Excel and hold positioned words,
   not table cells. Words within 4 points of each other vertically form one row, and
   pieces less than 1 point apart are joined (some numbers are split into two pieces).
   The positions of the five "Today" headings give ten column centres: previous day and
   today for each market pair. Each number is assigned to the nearest column centre.
6. **Reading rows.** A row with only a section name (`VEGETABLES`, `FISH` ...) starts a
   section. A row of market names sets which market each column pair means in that
   section. A row with a unit (`Rs./kg` ...) is a price row: the text before the unit is
   the item, the numbers are the prices.
7. **Values.** Commas are removed. `n.a.` becomes empty. Text that is not a number is
   ignored. A market with no value on both days (a grey cell: the market does not sell
   the item) gives no row.
8. **Combining.** Each report's rows are cached in `cbsl_output/parsed_cache/`. All
   reports are combined, the standard names from `item_names.csv` are added, and
   `change` and `change_pct` are computed from `prev_price` and `price`.

No value is corrected, estimated or interpolated. Misreads therefore stay in the data
until the parser is fixed (see below).

## Known issues

- **Misread values.** A few numbers are read wrongly from the PDFs. A known case:
  Linna, Retail, Negombo on 2026-01-13 reads Rs. 12,220 (probably 1,220). Check values
  that are far from the item's usual range before relying on them. Very high prices are
  not always errors: carrot reached Rs. 2,100/kg in January 2024 and lime Rs. 2,500/kg
  in October 2025.
- **Items in the wrong section** in the reports (Green Chilli and Lime to December
  2020; Apple, Orange and Pineapple on 7 and 8 January 2021) are corrected in
  `section_std`; `section` keeps what was printed.
- **Reports that cannot be read.** Four reports after July 2020 are not in the dataset
  because their PDFs are not in the usual form: 2022-03-16 (one page), 2025-09-24 and
  2025-09-25 (no text, probably scanned images) and 2026-04-15 (one small page). Reading
  them would need OCR.
- **Re-issued reports.** When CBSL published two files for the same day, only the later
  file is used.
- **Sinhala and draft versions** of reports are skipped when an English version exists.

## Updates, versions and changes

The GitHub Actions workflow runs Monday to Friday at 14:30 UTC (8:00 PM Sri Lanka time).
CBSL publishes on weekdays; a rare weekend report is picked up on Monday. On a day with
a new report it commits the new month's rows and refreshes the files on the
`data-latest` release. Each commit message gives the latest report date included.

`data-latest` always holds the newest data and is replaced daily. For work that must be
reproducible, use a **monthly snapshot**: on its first run each month, the workflow
creates a release tagged `data-YYYY-MM` with the full CSV and Excel files as they were
that day. Snapshots are never changed. Cite the snapshot you used.

Changes to columns, names or processing are listed in [CHANGELOG.md](CHANGELOG.md).

Rows are not edited by hand. If the parser is corrected, the affected reports are
re-parsed and the change appears in thea git history.

## Source and terms

Data: Central Bank of Sri Lanka, Daily Price Reports. Credit CBSL when you use it. This
project is not affiliated with CBSL and adds no restrictions of its own to the data;
users are responsible for complying with CBSL's terms, and commercial use may require
CBSL's permission. See the [README](README.md#data-source-licence-and-disclaimer).
