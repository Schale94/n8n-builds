# K002 test results (27.11.2026, synthetic data)

Ground truth (`data/out/ground_truth.json`, seed 20261127): 120 requests, 4 already `drafted` (must be skipped), 116 `new`, expected 104 drafts and 12 errors (3 unknown_event, 3 unknown_supplier, 2 unknown_template, 2 bad_supplier_email, 2 bad_event_date).

| # | Scenario | Execution | Result |
|---|---|---|---|
| 1 | First pass | 278 (`max_drafts` 1), then 279 (full) | Pass: 1 + 103 = 104 drafts, 12 errors with the expected reasons, 4 seeded rows untouched. Statuses and log match. |
| 2 | Second pass, nothing changed | 280 | Pass: 0 `new` rows read, no drafts, no writes. |
| 3 | One new row added | 281 | Pass: exactly 1 draft (R121), 1 log row. |
| 4 | Invalid rows | 278, 279 | Pass: no draft for any of the 12; all logged with a reason. |
| 5 | Gmail call fails | 286, 287 (pinned data) | Pass for our handling: with a simulated `{error: ...}` from the Gmail node, `draft_failed` is counted and logged and the row status stays `new`. Gmail, the status write and the log write were pinned, so the real shape of a Gmail error and the real Sheets responses were not tested. |
| 9 | Every attempted draft fails, no invalid rows | 287 (before the guard), 288 (after) | 287 showed an empty `updates` list that would still be sent to `values:batchUpdate`. A guard node `Has status updates` now skips the status write when `updates` is empty. 288 (pinned): the status write is skipped, 2 `draft_failed` log rows are appended. |
| 10 | Guard, normal mixed pass | 289 (pinned) | Pass: 1 draft, 1 error; the status write and the log append run as before. |
| 7 | Only invalid rows in a pass (found in review) | 282 failed, 283 | Fixed: the invalid branch now reaches `Collect results` through `Join branches`. 283: 2 invalid rows got `status = error` and 2 log rows. Execution 282 failed before the fix (Code node read a node that had not run). |
| 8 | One valid and one invalid row together | 284 | Pass: 1 draft, 1 error, 2 log rows, no duplicates. |
| 6 | Special characters | 279 | Pass for the built text: quotes, accents, `<b>` and `;` pass through unchanged. The text in Gmail was not inspected by the assistant; the author opened two drafts in Gmail (one with `&`, `;`, accents and `##`), and they matched. Quotes and `<b>` were not checked in Gmail. |

Timings: execution 279 (103 drafts) took 54 s. Cost: 0 EUR, no LLM.

## Not covered

- The real Google Sheets response to an empty log append (never sent live).
- Real Gmail failures other than a rejected address (quota, expired credential), and a live mixed pass with one success and one failure.
- Draft content as rendered in Gmail (two drafts checked by hand; the rest in n8n only).
- Real data, a scheduled trigger, a clean-instance import.
- Duplicate protection if the status write fails after drafts exist.

## Real Gmail failure (2 Dec 2026, execution 298, not pinned)

One synthetic supplier (S026) and request (R128) were added to the demo Sheet only; they are not in `data/out/` or in the ground truth. The address has a double dot in the domain and passes the workflow's own check. Gmail answered `Bad request - please check your parameters`. The workflow logged `draft_failed`, skipped the status write (`updates` was empty), appended the log row and left the request as `new`. Afterwards R128 was set to `error` by hand so that it is not retried.

Execution 299, with no `new` rows, stopped after `Read new requests`; no later node ran and nothing was appended to the log.
