# K020: invoice PDFs from Gmail to Drive and a Sheet (parse, deduplicate, flag)

An n8n workflow that reads PDF invoices attached to e-mails, parses them with fixed rules (no LLM), stores each new PDF in a Drive folder and writes one row per invoice to a Google Sheet. Repeated invoices are marked as duplicates and not stored again; anything the rules cannot read with confidence is marked `needs_review` instead of being guessed.

Everything here runs on **synthetic data**. It is a demo of the automation, not a tested solution for real supplier invoices (see Limitations).

## The problem

The scenario comes from a freelance job post by a home builder (platform and wording not quoted here): about 150 to 200 invoices a month arrive by e-mail as PDFs, and an admin types each one into a sheet by hand, then checks for duplicates by eye.

## What it does

Gmail Trigger (or a Form Trigger for testing) -> split into PDF files -> Extract From File (PDF text) -> one Code node with the parsing rules -> read the existing Sheet rows -> one Code node that decides duplicate or conflict -> upload new PDFs to Drive -> one Code node that builds the rows -> append to the Sheet.

| Status | Meaning |
|---|---|
| `ok` | all fields found, sum and date plausible |
| `duplicate` | same supplier + invoice number + total as a known row; the PDF is not uploaded again, `dup_of` and `drive_link` point to the original |
| `needs_review` | one or more flags (below); the PDF is uploaded so a person can look at it |
| `error` | the Drive upload failed (`upload_failed`) |

| Flag | Cause |
|---|---|
| `no_text_layer` | the PDF has no text (scan or image); no OCR |
| `unknown_layout` | four or more of the required fields not found |
| `missing_field:...` | one to three required fields not found |
| `ambiguous_field:...` | two different values for the same field |
| `sum_mismatch` | net + VAT differs from total by more than 0.05 |
| `date_out_of_range` | issue date in the future or more than 400 days old |
| `conflict` | same supplier and invoice number as a known row, but a different total |

- The parser reads label + value lines (for example `Total due: 1,550.00 EUR`, `Ukupno s PDV-om 1.250,00 €`). It knows three layouts in the synthetic set (Croatian labels, English labels, mixed with a totals table). A new layout needs a new rule; until then it ends as `unknown_layout`.
- Amounts accept `1.234,56` and `1,234.56`; dates accept `DD.MM.YYYY.` and `YYYY-MM-DD`.
- Duplicate key: normalized supplier + invoice number + total (not a file hash).
- Rows are written one run at a time in a single execution, because parallel appends to a Sheet lose rows.
- No LLM, no external API except Google. Cost: 0.

## Results on the synthetic set

33 PDFs: 24 invoices in 3 layouts, 3 exact duplicates, 1 conflict, 2 image-only PDFs, 1 unknown layout, 1 wrong sum, 1 future date (`data/sample-invoices/`, expected values in `ground_truth.csv`). The parser output matched `ground_truth.csv` on every field of the 31 readable files and flagged the two image-only files as expected (form run, parser only; the unknown-layout file still yields supplier and currency, which `ground_truth.csv` now lists). The Gmail run (three e-mails with 12, 12 and 9 attachments) produced the expected 33 rows with the expected statuses. A second run of the same 33 files produced 30 `duplicate` rows without a new upload; the three files that have no usable key (two scans, one unknown layout) were stored again. Details: `tests/test-results.md`; expected rows: `sample-output/sheet_rows_gmail_run.csv`.

Because the rules and the test data were written together, this shows that the workflow works as designed. It does not show that the rules cover what real suppliers send. With a real client the rules are written from that client's own sample invoices.

## Limitations

- Synthetic data only; three layouts. The rules are fixed text patterns and must be adjusted per client.
- PDFs without a text layer (scans) are not read; they are stored and flagged.
- A file that has no complete key (no text, unknown layout) cannot be recognized as a duplicate, so the same scan sent twice is stored twice.
- Duplicates are decided against the Sheet and the earlier files of the same run. Oldest message first (sorted by the message `date`; that sort was not tested with a real Gmail run, the tested run happened to sort correctly).
- `date_out_of_range` compares with the current date: the sample invoices (November 2026) will be flagged once they are more than 400 days old.
- Two overlapping executions writing at the same time were not tested.
- Failures were not tested: the `error` status (failed Drive upload) was never triggered, and a failed Sheet append after the uploads would leave files in Drive without rows (a re-run then uploads them again). The Sheets nodes and the PDF extraction have no error branch; a damaged PDF was not tried.
- A row with status `error` or without a Drive link is ignored when looking for duplicates, so a resend after a failed upload is processed again.
- Names are compared without diacritics, so two suppliers that differ only by diacritics count as one.
- `inv_33` has the issue date 2027-03-01, so it stops being "in the future" after that day; change the date in `data/generate_synthetic.py` then.
- The exported JSON was assembled from the tested workflow and was not imported into a clean instance. The sort by message date was not run against a real Gmail mailbox. After a UI import, set the workflow timezone to `Europe/Zagreb` yourself (the import does not carry it).
- The Gmail trigger reads every message whose subject contains `K020` and that has a PDF attachment; adjust the query in the node.
- Google: Gmail read access is a restricted scope. An OAuth app in Testing mode gets refresh tokens that expire after 7 days (forum reports, official page not checked); reconnect the credential when it stops. Production use needs Google's verification, which was not looked into. The Sheet shows numbers with the locale's decimal separator.
- The form is public once the workflow is published, and uploaded files stay in the n8n execution log.

## How to use it

1. Create a Drive folder and a Sheet with a tab named `List 1` and this header row: `received_at, gmail_message_id, file_name, supplier, invoice_number, issue_date, net, vat, total, currency, status, flags, drive_link, dup_of, dup_key`.
2. In n8n, import `workflow/k020-invoice-intake.json` and set the workflow timezone (Settings) to your own. Replace `YOUR_SPREADSHEET_ID` (two nodes), `YOUR_DRIVE_FOLDER_ID` and the credentials (Gmail, Google Drive, Google Sheets).
3. Test with the form: run the workflow and upload files from `data/sample-invoices/`. For the Gmail path, publish the workflow and send mails with `K020` in the subject and PDF attachments to the connected mailbox.
4. Send the same files again to see the duplicate handling.

## Files

- `workflow/` n8n export (no credentials, placeholders for IDs)
- `code/` the four Code nodes as plain files, readable without n8n
- `data/sample-invoices/` the 33 synthetic PDFs and `ground_truth.csv`; `data/generate_synthetic.py` regenerates them (needs Microsoft Edge, Windows path in the script)
- `sample-output/` expected Sheet rows of the Gmail run
- `tests/test-results.md` what was run and what it showed

MIT license, see the repository root.
