# Contributing

Thank you for helping improve this dataset. The most useful contributions are reports of
wrong values and new item names, and both need no code.

## Report a wrong value

Open an issue with the **Data error** form. Please give:

- the date, item, price type (retail or wholesale) and market;
- the value in the dataset and the value printed in the CBSL report;
- a link to the report PDF (the `source_file` column gives its file name).

Values are never edited by hand: a wrong value is fixed by correcting the parser, so the
fix also applies to every other report with the same problem. If the parser cannot be
fixed, the value is listed in [DATA.md](DATA.md#known-issues).

## Add or correct an item name

CBSL sometimes renames items. When a report uses a name that is not in
[`item_names.csv`](item_names.csv), the daily run shows a warning. To map it:

1. Add a row to `item_names.csv`: `section` and `item` as printed, then `section_std`,
   `item_std` and a short `note` (when and why).
2. Only map two names to one product if they are the same product. Check that the
   prices continue across the change and that both names never appear in the same
   report. See the Sprat example in [DATA.md](DATA.md#item-names-and-renames).
3. Run `python cbsl_price_scraper.py --no-download` and check that the run shows no
   warning.

You can also open an issue with the **New item name** form instead.

## Change the code

```bash
pip install -r requirements.txt
python cbsl_price_scraper.py --no-download    # rebuild from the committed cache, no network
```

- **The parser.** A change to how PDFs are read only affects reports that are parsed
  again. To re-parse reports, delete their files in `cbsl_output/parsed_cache/` and run
  `python cbsl_price_scraper.py`: the scraper downloads and parses any report that has no
  cached result. Compare the new rows with the old ones before committing, and describe
  what changed in the pull request.
- **Columns or processing.** Add an entry to [CHANGELOG.md](CHANGELOG.md) and update
  [DATA.md](DATA.md), the README's column table and [`datapackage.json`](datapackage.json).
- **The download.** Keep the delay between requests (`--delay`, default 1 second). The
  scraper must stay light on the CBSL website.

### Pull request checklist

- [ ] `python cbsl_price_scraper.py --no-download` runs without errors or name warnings.
- [ ] No duplicate rows for the same date, `item_std`, price type and market.
- [ ] Documentation and CHANGELOG updated if columns, names or processing changed.
- [ ] No PDFs, full CSV or Excel files committed (they are git-ignored on purpose).

## Questions

Open an issue. This project is not affiliated with the Central Bank of Sri Lanka:
questions about how CBSL collects the prices should go to CBSL.
