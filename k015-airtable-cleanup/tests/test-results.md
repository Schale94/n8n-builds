# K015 test results (synthetic data, 7 Dec 2026)

Workflow: K015 Airtable cleanup (22 nodes). Test data: data/test-records.csv (40 records: 18 keep, 2 keep_no_date, 20 delete; ground truth frozen before the first run). Retention 14 days, cutoff 2026-11-23 on the test day.

| Run | Execution | Config | Expected | Actual | Airtable calls |
|---|---|---|---|---|---|
| 1 dry run | 428 | dry_run true | found 20, archived 20, deleted 0 | found 20, archived_new 20, deleted 0, status dry_run | 1 |
| 2 delete | 429 | dry_run false | already_archived 20, deleted 20, 20 records left | already_archived 20, archived_new 0, deleted 20, status ok | 3 |
| 3 repeat | 430 | same day | nothing to do, no new rows | found 0, status nothing_to_do | 1 |
| 4 Sheet failure | 431 | wrong archive tab on the append node | sheet_error, 0 deleted, alert | sheet_error, deleted 0, Telegram alert received | 1 |
| 5 delete failure | 432 | wrong table name on both delete nodes | retry after 30 s, delete_partial, records kept, alert | 2 batches failed (403), Wait 30 s, retry failed, delete_partial, deleted 0, alert received | 5 |
| 6 cleanup | 433 | errors removed, same rows | already_archived 20, deleted 20 | already_archived 20, deleted 20, status ok | 3 |

After the first review the workflow was changed (failed delete batches are collected and retried together, so the run row is written once; `retention_days` below 1 is rejected; the table name in the delete URL is URL-encoded). The checks below were repeated on the changed version with a fresh set of 20 old records (refs Y01 to Y20).

| Run | Execution | Config | Expected | Actual | Airtable calls |
|---|---|---|---|---|---|
| 7 Sheet failure again | 434 | wrong archive tab | sheet_error, archived_new 0, 0 deleted, alert | sheet_error, archived_new 0, deleted 0, Telegram alert received | 1 |
| 8 first delete fails, retry works | 435 | wrong table name on the first delete node only | retry after 30 s deletes all 20, one log row, status ok | both batches failed, waited 30 s, retry deleted 20 of 20, one run row, status ok | 5 |
| 9 error handler, try 1 | 436 | wrong sheet id, production run | handler runs | the run crashed at the run log, the handler did not run: it was not published | 1 |
| 10 error handler, try 2 | 437, handler 438 | same, handler published | handler runs and sends an alert | run crashed at the run log, handler execution 438 (mode error) succeeded | 1 |

## Checks against ground truth
- After run 2 the table held exactly the 20 records marked keep or keep_no_date (compared by ref: 20 of 20, no delete-record left).
- Boundary: 22 Nov (15 days) deleted; 23 Nov (14 days) kept; records without a date kept (2 of 2).
- Archive sheet after run 2: 20 rows, each record_id once. The formula in the notes field of R25 stayed plain text (values written as RAW).
- Retry: in run 8 the first delete failed and the retry deleted the records, so the retry URL gets its batch from the collected failures, not from the error output.
- Idempotence: run 2 found the 20 dry-run rows already in the sheet and added none.
- Failure tests (runs 4 and 5) left an extra 20 test records (refs X01 to X20, same dates) in Airtable; they were archived once in run 5 and removed in run 6, so the sheet holds 40 archive rows (20 from the main test, 20 from the failure test).

## API calls
The workflow counted 22 Airtable API calls across runs 1 to 10 (1 + 3 + 1 + 1 + 5 + 3 + 1 + 5 + 1 + 1). That number is calculated in the workflow from pages and delete requests; it is not read from Airtable. Connector calls (base creation, three seeds, one check) are not counted by the workflow and it is unverified whether they count toward the limit. Free plan limit: 1,000 per workspace per month.

## Not tested
- A real 429 response from Airtable (would spend calls); the 30 s wait and retry path was exercised with a 403 error instead.
- One batch failing while another succeeds in the same run (the design collects only the failed batches; both batches failed in runs 5 and 8).
- Scheduled trigger (daily 03:00); the workflow was run manually only.
- More than 100 matching records (pagination) and more than 10 deletions per batch beyond the 2 batches tested.
