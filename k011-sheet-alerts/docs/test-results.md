# K011 test results (27 Nov 2026, synthetic data)

Data: `data/generate_data.py` (seed 11), 200 invoices and 100 stock rows, dates relative to the generation day. Ground truth: `data/ground_truth.json`. Every row is synthetic (Demo Supplier, Demo Item). These tests show that the automation does what it was built to do. They do not show accuracy on real spreadsheets.

Execution numbers refer to the author's n8n instance and cannot be checked by the reader.

**Final run (executions 269 to 277):** the workflow JSON was imported into n8n (same instance it was built on), placeholders were replaced, the timezone was set by hand (UI import does not carry it), and every scenario below was run on that imported copy against a Sheet reset to its starting state. An earlier build of the same workflow had first run scenarios 1 to 6 (executions 262 to 268), including a dry version without the email and write steps (262). In the final version the invoice `amount` is no longer validated, so four overdue invoices with a garbage amount now alert (ground truth: 44 invoice alerts and 26 log rows instead of 40 and 30).

| # | Scenario | Execution | Result |
|---|---|---|---|
| 1 | First run on the whole Sheet | 269 | One email with 44 overdue invoices and 25 low-stock items; all IDs equal ground truth. 95 rows got state written (44 + 25 `alerted`, 16 + 10 `invalid`) and 26 rows were added to the log, in 3 write calls |
| 2 | Second run, nothing changed | 270 | 0 emails, 0 writes, 0 new log rows |
| 3 | Invoice paid, then reopened with a past due date | 271, 272 | Paid: state reset to `ok`, no email. Reopened: one email with only that invoice |
| 4 | Stock fixed, then dropped below minimum again | 271, 272 | Same as 3, in the same email as the invoice |
| 5 | Invalid rows (blank, text or non-ISO dates, unknown status, blank, text or negative quantities) | 269, 270 | Never in the email; logged once with the reason; marked `invalid` so they are not logged again |
| 6 | Email send fails (invalid recipient) | 273 | Error goes to the "Send failed" branch; no state written |
| 7 | State write fails after a successful send (broken URL) | 274, then 275 | Email sent, write tried up to 3 times, "Write failed" branch reached, state not written. Next run (275, URL restored) sent the same row again and wrote the state |
| 8 | `invoices` tab returns no rows | 276 | Stock side still reaches "Build digest" (nothing new, no email) |
| 9 | `stock` tab returns no rows | 277 | Invoice side still reaches "Build digest" (nothing new, no email) |

Scenarios 3 and 4 ran a pass between the change and the change back, so a flip inside one 15-minute interval was not tested (and is not detected, see README). Boundary rows (due today, quantity equal to minimum, paid invoices that are past due) never alerted. Scenarios 8 and 9 were simulated with a lookup filter that matches no row, not with a truly blank tab, and the other side was already in state `alerted`, so they only show that the chain keeps running, not that the other side produced new alerts.

## Not tested

- Import into a clean n8n instance (the import was into the instance the workflow was built on; credentials resolved by name).
- A truly blank tab (header only or no header).
- Real Sheets with mixed date formats, merged cells, comma decimals or locale-specific date display.
- Delivery to a mailbox other than the test account; Gmail daily sending limits.
- Lists much longer than 69 rows in one plain-text email.
- Concurrent edits to the Sheet while a run is in progress.
- Unattended operation: the 15-minute schedule trigger exists, but the workflow was never published or left running.
