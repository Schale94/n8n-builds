# K002: Sheet row to Gmail draft (supplier emails)

An n8n workflow that turns rows in a Google Sheet into ready-to-review Gmail drafts. It never sends anything.

## Problem

A small event-planning business (the source was a public freelance job post, anonymised) writes the same supplier emails by hand: availability checks, quote requests, booking confirmations, final details. Each one repeats facts that already live in a spreadsheet: the couple, the date, the venue, the guest count.

## What this does

1. Reads rows with `status = new` from the `requests` tab.
2. Looks up the event, the supplier and the email template for each row.
3. Validates the row. A bad row is not guessed at: it gets `status = error` and a reason in the `log` tab.
4. Fills the template and creates a Gmail **draft** for the supplier (text only, never sent).
5. Writes `status = drafted`, the draft id and a timestamp back to the row (skipped when there is nothing to write), and appends a line to `log`.

A second run does nothing unless there are new rows.

## Sheet layout

Tabs: `events`, `suppliers`, `requests`, `templates`, `log`. Headers are in `data/out/*.csv` (`log.csv` is header only; the workflow appends to it). Template placeholders: `{{couple}}`, `{{event_date}}`, `{{venue}}`, `{{guest_count}}`, `{{supplier_name}}`.

## Validation reasons

`unknown_event`, `unknown_supplier`, `unknown_template`, `bad_supplier_email`, `bad_event_date` (must be a real ISO `YYYY-MM-DD` date), `unfilled_placeholder`.

## Test data (synthetic)

`data/generate_k002.py` is a seeded, standard-library-only generator. It writes 40 events, 25 suppliers, 120 requests, 4 templates and `ground_truth.json`. All people and companies are invented; supplier addresses use the reserved domain `example.test`, so no real recipient exists. Results: `docs/test-results.md`.

## Import

1. Create a Google Sheet with the five tabs and import the CSVs from `data/out/` (set the cells to plain text so ISO dates stay text).
2. Import `workflows/k002-supplier-drafts.json` into n8n.
3. Replace `YOUR_SPREADSHEET_ID` (in the `Config` node and in the four Google Sheets nodes) and the credential placeholders: Google Sheets OAuth2 and Gmail OAuth2.
4. Set `max_drafts` in `Config` to `1` for a first run, then raise it.

Credentials needed: Google Sheets OAuth2 (read and write) and Gmail OAuth2 (create drafts). No LLM, no other API key.

## Limitations

- Drafts only. Sending is out of scope on purpose.
- Email validation is deliberately simple (an `@`, a dot after it, no spaces).
- If the status write-back fails after drafts were created, the next run would create them again. The write has retries (3 attempts) but no error branch and no log entry, because the log is written after it. There is no deduplication. Reading the sheets has no error branch either.
- A Gmail failure is logged as `draft_failed` and leaves the row as `new`, so the next run tries it again. An address that passes the simple check but is rejected by Gmail is therefore retried on every run until someone fixes it. The `Has status updates` node skips the status write when there is nothing to write. One real failure was tested (an address with a double dot in the domain, see `docs/test-results.md`); other failure cases used pinned data only.
- Timestamps are written in UTC, although the workflow timezone is Europe/Zagreb. Fine for a synthetic demo; format them locally for real use.
- Tested on synthetic data only; real sheets will have messier data.
- Not published or scheduled: it starts from the Manual Trigger.

## License

MIT, via the `LICENSE` file at the root of the n8n-builds repository (not copied into this folder).

## Next

QuickBooks, a form as the input, several languages, attachments, sending after a manual approval.
