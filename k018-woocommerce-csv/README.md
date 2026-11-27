# K018: supplier CSV to WooCommerce import (validate, map, report)

An n8n workflow that takes a supplier's product CSV, checks every row against a fixed rule set, and returns a ZIP with:

- `wc_import_001_of_008.csv`, `wc_import_002_of_008.csv`, ...: rows in the WooCommerce product import schema, ready for the built-in importer, split into files of up to 1,000 rows (each upload and import run is shorter; 7,250 rows give 8 files)
- `error_report.csv`: one line per rule hit (row, SKU, rule, action, offending value); `row` is the data row number, the header is not counted
- `summary.json`: counts per rule

Everything here runs on **synthetic data**. It is a demo of the automation, not a tested solution for real supplier files (see Limitations).

## The problem

A typical B2B scenario: a wholesale exporter with a catalog of several thousand products needs it loaded into WooCommerce from supplier CSVs, without duplicate SKUs, and with unverified data marked instead of silently imported. Doing that by hand means scanning thousands of rows for the same handful of mistakes.

## What it does

Form upload (n8n Form Trigger) -> Parse CSV -> one Code node with the rules -> Zip -> download. Errors in Parse CSV, in the Code node and in Zip end on an error page.

| Rule | Check | Action |
|---|---|---|
| R00 | SKU (`item_no`) missing | reject |
| R01 | SKU already seen in an accepted row | reject (first occurrence is kept) |
| R02 | name empty | reject |
| R03 | price not a positive decimal | reject |
| R04 | HS code missing | flag |
| R05 | HS code not 6 to 14 digits | flag, field cleared |
| R06 | country of origin not 2 letters | flag, field cleared |
| R07 | quantity not a non-negative integer (`R07_invalid_qty`) | flag, stock set to 0 |
| R08 | category missing | flag |

- **Reject**: the row is left out of the import files and only appears in the error report.
- **Flag**: the row is imported as a draft (`Published = -1`) with the reasons in `meta:k018_review`, so nothing unverified goes live.
- Name, Categories and Description (and the SKU and detail columns of the error report) get a leading apostrophe when they start with `=`, `+`, `-` or `@`, so a spreadsheet will not treat them as formulas. Side effect: the apostrophe is written into the import file, so a product name that really starts with `-` or `+` is imported with a literal apostrophe. SKU, weight and HS code in the import files are not escaped (price is protected by the price rule).
- Rules are matched loosely in a few places: SKU comparison ignores letter case (R01), spaces inside an HS code are removed (R05), a country code is upper-cased before the check (R06), and a price may have at most two decimals with a dot (R03, so `12.345` and `1,50` are rejected).
- No LLM and no external API are involved. Cost: 0.

## Results on the synthetic catalog

7,400 rows with 400 injected errors (60 duplicate SKUs, 40 empty names, 50 bad prices, 80 missing HS codes, 70 invalid HS codes, 40 bad countries, 30 bad quantities, 30 missing categories). For rules R01 to R08 the rule set finds every injected error and reports nothing else (`node tests/run_ground_truth.js`, and the same counts from the full n8n form run). R00 (missing SKU) is not part of the test data. 7,250 rows go to the import files (8 files, 250 rows of them drafts), 150 are rejected. The n8n execution log shows about 10 seconds for a full form run on a self-hosted instance, both before and after the split into several import files. The files in `sample-output/` come from one such run.

Because the rules and the test data were written together, this shows that the workflow works as designed. It does not show that the rules cover what real suppliers send.

## WooCommerce importer behaviour observed (WooCommerce 11.3.1 on one local test site, 10-row probe file)

- A duplicate SKU inside one file: the first row is created, the later one is not imported ("A product with this SKU already exists").
- An invalid country of origin (for example `GER`) makes the importer reject the whole row. That is why the workflow clears invalid country values and flags the row instead.
- The importer's own failure report is an on-screen list only, which is why the workflow writes `error_report.csv`.
- The HS code and country columns (`Commodity code (HS code)`, `Country of origin`) appeared in the importer's column mapping on the 11.3.1 test site; the importer documentation (https://woocommerce.com/document/product-csv-importer-exporter/, read on 27 Nov 2026) lists customs columns as new in 11.3. On older versions they may be missing, which was not tested.
- Not tested: how the importer treats an invalid HS code, and whether the duplicate above is counted as skipped or failed.

## Limitations

- Synthetic data only. Real files will have mistakes this rule set does not anticipate; the rules need adjusting against real data for each client.
- Input column names are fixed (`item_no, title, category, price, qty, weight_kg, hs_code, origin, description`). Other layouts need a mapping step. Header names are trimmed (spaces are tolerated, and a byte-order mark is tolerated by the Code node; not tested through the n8n CSV parser), but they must otherwise match exactly.
- Simple products only. No variations, images, tags or attributes.
- Weight is copied unchanged from the input. It is not checked or escaped.
- HS code and country checks are format checks, not lookups. A well-formed but wrong code passes.
- The form is public once the workflow is published, and uploaded files stay in the n8n execution log. Use authentication and execution pruning for anything real.
- The "Respond When" setting of the Form Trigger must stay on its default. `Using Response Nodes` fails with a 500 error because no Respond to Webhook node exists.

## How to use it

1. In n8n, import `workflow/k018-woocommerce-csv-validator.json`. No credentials are needed.
2. Publish the workflow and open the form URL (path `k018-supplier-csv`).
3. Upload a supplier CSV (try `data/supplier_catalog_synthetic.csv`) and download the ZIP.
4. In WooCommerce: Products, Import, choose one `wc_import_NNN_of_MMM.csv` file (repeat for each file), leave "Update existing products" off, check the column mapping, run the importer.

## Files

- `workflow/` n8n export (no credentials, no instance URL)
- `code/validate_and_map.js` the Code node source
- `data/` synthetic catalog, ground truth, a 10-row probe file, and the generator (`generate_synthetic.py`, seed 18)
- `tests/run_ground_truth.js` runs the rules against the ground truth (Node.js)
- `sample-output/` what the workflow returns for the synthetic catalog (unzipped)

## License

MIT (see the repository LICENSE).
