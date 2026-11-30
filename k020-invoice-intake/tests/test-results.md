# K020 test results (30 Nov 2026, self-hosted n8n instance, synthetic data)

All runs used the 33 PDFs in `data/sample-invoices/`. Statuses are compared with `ground_truth.csv`.

| Run | What | Result |
|---|---|---|
| Text extraction probe | one PDF through Extract From File (PDF) | text comes out line by line, label and value on the same line, diacritics intact, table rows one line per item |
| Parser only (form, execution 293) | 33 PDFs, parser node | all fields of all 33 files equal to ground truth; parser node 76 ms for 33 files, whole execution about 4 s |
| Form run 1 (execution 294, 85 s) | 33 PDFs into an empty Sheet and Drive folder | 33 rows; 30 PDFs uploaded; 3 duplicates not uploaded; conflict, no-text, unknown-layout, wrong-sum and future-date rows flagged as expected |
| Form run 2 (execution 295, 15 s) | same 33 PDFs again | 30 `duplicate` rows without upload; 3 new rows for the files without a key (`inv_29`, `inv_30`, `inv_31`) |
| Form run after the review fixes (execution 297, 81 s) | the regenerated 33 PDFs (supplier renamed), empty Sheet and Drive folder | 33 rows with the expected statuses and flags (24 `ok`, 3 `duplicate`, 1 `conflict`, 2 `no_text_layer`, 1 `unknown_layout`, 1 `sum_mismatch`, 1 `date_out_of_range`); 30 PDFs in the Drive folder |
| Gmail run (execution 296, 79 s) | three e-mails with 12, 12 and 9 PDF attachments, polled once | 33 rows, all statuses as expected, real Gmail message ids in the Sheet, duplicates found across messages |

## What this does not show

- The code changes made after the review (stricter dates and amounts, diacritics in the duplicate key, rows with `error` ignored as originals, message id in file references) were run in one form run (execution 297) and on sample texts for the edge cases; the Gmail path was not run again after them.
- Real invoices. The layouts were written together with the rules.
- Scanned or image-only invoices (they are only flagged).
- Sorting by message date (introduced after the Gmail run; the run sorted by message id and happened to put the duplicate message last).
- Overlapping executions, a failed Drive upload (the `error` status was not triggered), a Gmail token that expires.
- Importing the exported JSON into a fresh instance (the export was assembled from the tested workflow; not imported).
