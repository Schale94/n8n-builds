# K011: a Google Sheet that warns you by itself

An n8n workflow that watches two Google Sheet tabs and sends **one email per run** listing everything that newly crossed a line:

- an **invoice** that is `open` and past its due date, and
- a **stock** row where `qty` dropped below `min_qty`.

A row is reported once. When an email is sent, the state is written back only after the send succeeded (at-least-once, see Limitations); invalid rows and resets are written even when no email goes out. When the problem goes away (invoice paid, stock refilled) the row is reset, so the next time it happens counts as new. No LLM and no per-use cost (you still need an n8n instance and Google accounts).

> **Synthetic data only.** All data in this repository is generated (`data/generate_data.py`). The tests show that the automation does what it was built to do. They do not show accuracy on a real company's spreadsheets, which will have messier dates, columns and habits. Rules are meant to be adapted per client.

## The problem

A Sheet is passive. A red cell for a late invoice or low stock stays invisible until someone opens the file. Small teams run on spreadsheets and want a message the moment something crosses a line, without buying an ERP. (Based on a public small-business discussion; no names or links kept.)

## How it works

1. Every 15 minutes (or manually) it reads the `invoices` and `stock` tabs.
2. Per row it applies deterministic rules (plain code):
   - invoice alert: `status = open` and `due_date` earlier than today (Europe/Zagreb);
   - stock alert: `qty < min_qty` (equal is not an alert);
   - invalid row (invoice: non-ISO or blank date, or status other than `open` or `paid`; stock: `qty` or `min_qty` that is not a plain non-negative integer, so blank, text, negative, decimal or with a thousands separator; status is compared case-sensitively): never alerts, logged once in the `log` tab and marked `invalid`. The invoice `amount` is only shown in the email, it is not validated.
3. The state lives in the row itself (`alert_state`, `alerted_at`), so no extra database is needed.
4. If there is at least one new alert it sends **one plain-text email**, and only after the send succeeds it writes the state back.
5. State writes are batched: at most **3 write calls** per run (invoices, stock, log) plus 2 read calls (more if a read is retried).
6. If the send fails, the state is not changed, so the next run reports the same items again.

## Sheet layout (do not insert or move columns)

| Tab | Columns |
|---|---|
| `invoices` | invoice_id, supplier, amount, due_date (YYYY-MM-DD), status (`open` or `paid`), alert_state, alerted_at |
| `stock` | sku, item, qty, min_qty, alert_state, alerted_at |
| `log` | timestamp, run_id, tab, row_id, event, detail |

Reading is by header name, but **state is written to fixed column letters** (invoices F:G, stock E:F). If you insert or move columns, the workflow writes into the wrong cells. Keep the layout or edit the `cols` line in **Prepare sheet writes**.

`data/invoices.csv` and `data/stock.csv` are importable examples.

## Set up

1. Create a Google Sheet with the three tabs above (or import the CSVs; importing may turn the date column into locale-format dates, so keep `due_date` as ISO text). Tested on the author's n8n instance (version not recorded) with Google Sheets and Gmail OAuth2 credentials (the Sheets and Gmail APIs must be enabled).
2. Import `workflows/k011-sheet-alerts.json` into n8n.
3. Replace the placeholders:
   - `YOUR_SPREADSHEET_ID` in three places: **Read invoices**, **Read stock** and the `base` line of the Code node **Prepare sheet writes**;
   - `YOUR_TEST_RECIPIENT@example.com` in **Send digest email**;
   - credentials (the file only contains the placeholder id `YOUR_CREDENTIAL_ID`): Google Sheets OAuth2 for the read nodes and **Write to Sheet**, Gmail OAuth2 for the send node. Select your own credentials in each node.
4. **There is no dry-run mode.** Running **Manual start** reads the Sheet, sends a real email to the recipient you set and writes state back. Use a test Sheet and your own address for the first run. Publish only when you want the 15-minute schedule to run.

Workflow timezone is `Europe/Zagreb`. The file contains the timezone, but it was not applied when imported through the n8n UI, so check it in the workflow settings after import. Change it there and in the `today` line of **Evaluate invoices** if you need another one.

## Test results

Nine scenarios (6 core plus 3 failure and empty-tab tests) on 200 invoices and 100 stock rows. The ground truth was written before the first run and revised once afterwards (the invoice amount is no longer validated): see `docs/test-results.md`. Short version: the first run found exactly the 44 overdue invoices and 25 low-stock items in the ground truth, a repeat run sent nothing, resets and re-alerts worked, invalid rows were logged once, a failed send left the state untouched, a failed state write was retried and caught, and a tab that returned no rows (simulated with a filter) did not stop the other one.

## Limitations

- **Delivery is at-least-once.** If the email is sent but writing the state fails (revoked token, quota, protected range), the write is tried up to 3 times and then goes to the **Write failed** branch, and the same list is sent again on every run (every 15 minutes) until the write works again. If the write partly succeeds (for example invoices written, stock not), the state is partial. Like a failed send, a failed write is visible only in the execution data.
- **A failed send is visible only in the execution data.** The execution still ends as successful and n8n sends no notification. A failed send also delays logging of invalid rows and resets. For unattended use add an error workflow or an alert on the **Send failed** branch.
- **Amount is not validated.** It is copied into the email as it appears in the Sheet, so a garbage amount on an overdue open invoice still alerts.
- **Dates** must be ISO (`YYYY-MM-DD`). Format is checked, not validity, so `2026-02-30` is accepted and compared as text. If your Sheet shows dates in a locale format, whole tabs can become invalid (only log rows, no email). Check the first run's output.
- **Sorting or inserting rows while a run is in progress** can write state to the wrong row (writes use the row number from the read). Sorting between runs is safe.
- **Fast flip.** An invoice paid and reopened (or stock refilled and dropped again) within one 15-minute interval is not reported again, because the reset was never seen.
- A blank `invoice_id` or `sku` is not handled specially and was not tested. Cell text goes into the plain-text email unchanged, so a line break inside a cell can look like an extra list item.
- A failed read of a tab stops the whole execution (no email, no log row); the read is tried up to 3 times first.
- Two runs at the same time (for example a manual start while the schedule fires) can send two emails, because the state is written only after the send. A retried log write can duplicate log rows.
- Time: log timestamps and `alerted_at` are UTC; the "today" comparison uses Europe/Zagreb.
- The email is plain text and lists every new item. Very long lists, Gmail daily sending limits and delivery to other mailboxes were not tested. A tab that returns no rows (simulated with a filter) does not stop the other tab; a truly blank tab was not tested.
- No Slack, WhatsApp or per-row thresholds. Possible next steps.

## Files

- `workflows/k011-sheet-alerts.json`: workflow with placeholders. An earlier version of this file was imported into n8n, the placeholders were replaced and the six scenarios plus the extra failure tests were run on that imported copy; this file was written by hand from that copy's details with the placeholders put back, not exported directly, so key order may differ from a real export. It was imported into the same instance it was built on, not a clean one.
- `data/generate_data.py`, `invoices.csv`, `stock.csv`, `ground_truth.json`: synthetic data and expected results. Dates are relative to the day the generator ran, so the ground truth is only valid on that day (rows due "today" become overdue the next day). Re-run the generator on the day you test.
- `docs/test-results.md`: scenarios and execution results.

License: MIT (repository root).
