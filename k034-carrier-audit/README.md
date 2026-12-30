# K034: check a carrier invoice against the shipments you sent, before billing clients

An n8n workflow for a company that ships for several clients and has to pass the carrier cost on. A person uploads two CSV files: the shipments that were sent (with the expected cost) and one carrier invoice. Fixed rules compare them in cents. Shipments that agree go to `ready_to_bill`, everything else on the invoice goes to `exceptions` with the reason. Shipments that are not on the invoice are only listed in `runs`. No language model is involved.

Everything here runs on **synthetic data** (SAMPLE clients, made-up tracking numbers, codes and prices). The invoice file follows **the column positions of a UPS billing data file as described in a secondary source** ([dimweigh.com](https://dimweigh.com/blog/how-to-read-ups-billing-data-file), read on 28 Dec 2026). It was **not tried on a real carrier invoice**, and the official UPS documentation was not checked.

## The problem

The idea comes from a request found online (source and wording not quoted here): compare carrier invoice files with the shipments that were sent, before the cost is billed to clients. The request also asked for accounting and carrier connections; this build covers only the comparison of two files.

A carrier invoice has one row per charge, not per shipment: freight, fuel, surcharges and later corrections are separate rows, and a charge can also arrive on a later invoice. Someone has to add the rows up per shipment, compare them with what was expected, and notice what was charged twice, before the cost is billed to the client.

## What it does

`Upload files` (form, two CSV files) -> `Config` -> `Read shipments CSV` -> `Pick invoice file` -> `Read invoice CSV` -> `Read charge history` (earlier charges from the Sheet) -> `Reconcile` (Code, all rules) -> `Safe to write?` -> `Write audit (atomic)` -> `Result page`. A refused file, a history that cannot be read, an error in the rules and a failed write end on `Problem page`.

| Tab | Content |
|---|---|
| `exceptions` | shipments and charges that need a person, with the flags and an empty `reviewer_decision` column |
| `ready_to_bill` | shipments without any flag. **This is a list of carrier costs, not an invoice**: no margin, no tax |
| `charges` | every invoice row, also used as the history for repeated charges |
| `runs` | one row per invoice: counts, totals, shipments that are not on this invoice yet |

A shipment that is not on this invoice is only counted and listed in `runs` (`not_billed`). That is information, not an error: it may come on a later invoice, it was already on an earlier one, or it is on this invoice under a damaged number. In the sample, S-040 is counted as not on the invoice, because its charge has the number `7.94E+11`; that charge is in `exceptions`.

| Flag | Cause |
|---|---|
| `cost_difference` | billed and expected cost differ by more than 0.50, in either direction; not set together with `previously_billed`, because a late charge is only a part of the cost |
| `surcharge` | any charge that is not freight or fuel, also when the total is within the limit |
| `correction` | the carrier marked the row as an adjustment |
| `credit` | a negative amount |
| `duplicate_charge` | same package, same charge code and same amount twice, on this invoice or an earlier one |
| `previously_billed` | the shipment was already on an earlier invoice |
| `not_in_shipments` | the number is only on the invoice |
| `duplicate_shipment` | the number is on more than one row of the shipments file |
| `missing_expected_cost`, `missing_tracking`, `invalid_tracking` | the value is missing or cannot be read (for example `7.94E+11`, a number damaged by a spreadsheet program) |

**The whole file is refused, and nothing is written,** when the number of columns is wrong, a file is empty, the two files are swapped, there is more than one invoice in the file, the invoice was already processed, an amount cannot be read, the charges do not add up to the invoice total, or the four tab ids in `Config` are not set.

## The decision: all four tabs are written in one request

If a run failed between two write steps, half an invoice would be in the Sheet and the next run would treat it as already processed. So the four tabs are written with one `spreadsheets.batchUpdate` call, which Google applies completely or not at all. In the test the last of the four parts was made invalid, and no row appeared in the other three tabs.

A history that cannot be read stops the run for a similar reason: without it, a repeated charge would silently pass.

One amount that cannot be read refuses the whole invoice, and the page names the row. Without that amount the invoice total cannot be checked, so a missing row would go unnoticed. The corrected file can be sent again, because nothing was saved.

## Results on the synthetic set

Invoice A (41 shipment rows, with 14 traps): 29 ready, 12 to review, 2 not on this invoice. Invoice B (6 shipments, a week later): 4 ready, 2 to review; both charges for shipments already billed on A were caught. All statuses and flags match `data/ground_truth.csv`. The current code gave these results in n8n on 30 Dec 2026, with both invoices uploaded through the form, and every row in the Sheet was equal to the offline run. Details, failure tests and what was not tested: `tests/test-results.md`.

The rules and the data were written together, so this shows that the workflow does what was designed. It does not show that it covers real invoices.

## Limitations

- Not tried on a real UPS file. Whether the charges on a real invoice always add up to the invoice amount is not confirmed by the source.
- One layout only. FedEx uses a different one and is not supported.
- The shipments file must contain the expected cost, with freight and fuel included. Without it only the checks for repeated, unknown and extra charges are useful.
- The currency comes from `Config`; the file is not checked for it.
- Amounts must look like `1234.56`. A thousands separator, a decimal comma or `.50` cannot be read and refuses the file.
- An approved exception does not move to `ready_to_bill` by itself.
- The same invoice sent twice at the same moment can be written twice.
- Rows are written by column position; do not insert or move columns.
- The form has no login and the workflow sets no file size limit. Anyone with the link can upload files once the workflow is active; turn on Basic Auth in `Upload files` before real use.
- The upload was tested in one desktop browser only, not on a phone.
- The export has placeholders. It was imported into the same n8n instance as a new workflow (run 701): both files were read, and it stopped at Google Sheets because no credential was chosen, as expected. It was not tried on another n8n instance.

## How to import

1. Create a Google Sheet with four tabs and these header rows, in this order:
   - `exceptions`: `run_id, invoice_number, tracking_number, shipment_id, client, expected, billed, difference, flags, reviewer_decision`
   - `ready_to_bill`: `run_id, invoice_number, tracking_number, shipment_id, client, billed, currency`
   - `charges`: `run_id, invoice_number, invoice_date, invoice_row, shipment_key, tracking_number, charge_code, charge_description, classification, category, amount, amount_as_received`
   - `runs`: `run_id, invoice_number, invoice_date, ready_to_bill, needs_review, not_billed, ready_total, review_total, charges_read, invoice_total, not_billed_shipments`
2. In n8n: Workflows, Import from file, `workflow/k034-carrier-audit.json`.
3. In `Config`, set `spreadsheet_id` and the four `gid_...` values (the number after `gid=` in the address of each tab). Change `tolerance` and `currency` if needed.
4. Choose your Google Sheets credential in `Read charge history` and `Write audit (atomic)`.
5. Execute the workflow, open the form and upload `data/shipments_a.csv` and `data/invoice_a.csv`.

Needs a Google Sheets OAuth2 credential (no values in this repository). There is no language model; Google Sheets API calls are free within their quota, n8n has its own costs.

## Files

- `workflow/`: the export. `code/reconcile.js`: the rules, the same code as in the workflow.
- `data/`: the synthetic files, the script that makes them, and the expected results.
- `tests/`: `run_ground_truth.js` (offline, `node tests/run_ground_truth.js`), `test_feed.js` (the code that makes the same files inside a separate test workflow, which is not included), `test-results.md`.
- `sample-output/`: three of the four tabs after invoices A and B were uploaded through the form (runs 697 and 698). `charges` is left out, it repeats the invoice rows. One client is named `=1+1` on purpose; it is text in the Sheet, but a spreadsheet program that opens the CSV may calculate it.

MIT license, see `LICENSE`.
