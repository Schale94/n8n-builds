# K015: Airtable cleanup with archive-first deletion (n8n)

An n8n workflow that finds Airtable records older than 14 days, copies them to a Google Sheet, checks that the copy is really there, and only then deletes them from Airtable. It runs once a day and writes one log row per run.

Everything here runs on **synthetic data**. It is a demo of the automation, not a tested solution for a real database (see Limitations).

## The problem

The scenario comes from a freelance job post (platform and wording not quoted here): a company's Airtable base fills up with website visitors. Records older than 14 days should be cleared every day, and the cleared records should be exported to a Google Sheet every week.

Because the records are deleted every day, a weekly export would find nothing left. So this build writes each day's records to the sheet before it deletes them. Every sheet row has an `archived_week` value (for example `2026-W50`), so a weekly export is a filter on that column.

## What it does

`Daily schedule` (03:00, Europe/Zagreb) or `Manual run` -> `Config` -> `Compute cutoff` -> `Find old records` (Airtable search with a date formula) -> `Guard and prepare` -> `Read archive ids` -> `Split new and known` -> `Append archive` -> `Verify archive` -> `Confirm and batch` -> `Delete batch` (10 records per request) -> `Collect failures` -> `Any failed?` (failed batches wait 30 s in `Wait 30s` and go through `Retry delete` once) -> `Build run row` -> `Append run log` -> Telegram alert on problems.

**The decision this build is about: archive first, delete only what is confirmed in the sheet.**

- Records are matched by their Airtable record id. A second run does not add the same row twice.
- After the append, the workflow reads the archive sheet again. Only ids it can see there are deleted.
- The date is checked twice: by the Airtable formula and again in a Code node. A record without a date is never deleted.
- If the sheet write fails, nothing is deleted and an alert is sent.
- If a delete request fails, the workflow waits 30 seconds and tries once more. After that it logs `delete_partial` and sends an alert. The records stay in Airtable and in the sheet.
- `dry_run` in `Config` (default `true`) archives but does not delete. Set it to `false` for real runs.

The run log (`runs` tab) has one row per run: run id, cutoff date, how many records were found, archived, deleted, how many Airtable API calls the run used, and a status (`ok`, `dry_run`, `nothing_to_do`, `search_error`, `sheet_error`, `delete_partial`, `verify_mismatch`).

## Why the call counter

The Airtable Free plan allows 1,000 API calls per workspace per month (Airtable help, checked 7 Dec 2026). A run uses one call per page of 100 found records plus one call per 10 deleted records. The log row stores that number, so you can see the monthly use.

## Files

- `workflows/k015-airtable-cleanup.json`: the main workflow (22 nodes).
- `workflows/k015-error-handler.json`: sends a Telegram message when a run crashes.
- `data/test-records.csv`: 40 synthetic records with the expected action (ground truth).
- `tests/test-results.md`: what was run and what came out.

## Setup

1. Airtable: a base with a table `visitors` and the fields `visitor_name` (single line text), `email` (email), `visit_date` (date, no time), `source` (single select: web, event, referral), `notes` (long text), `ref` (single line text).
2. Google Sheet with two tabs. `archive`: `record_id, ref, visitor_name, email, visit_date, source, notes, archived_at, archived_week, run_id`. `runs`: `run_id, run_at, cutoff_date, dry_run, found, guard_rejected, already_archived, archived_new, confirmed, deleted, delete_failed, airtable_calls, status`.
3. In n8n create credentials: Airtable (Personal Access Token or OAuth2 with `data.records:read` and `data.records:write`, access to the base), Google Sheets OAuth2, Telegram. The workflow uses `airtableOAuth2Api`; if you use a token, change the authentication on `Find old records`, `Delete batch` and `Retry delete`.
4. Import the two JSON files. Set the credentials on the nodes. In `Config` set `base_id`, `sheet_id` and `telegram_chat_id`. Set the error workflow in the workflow settings.
5. Check the timezone in the workflow settings (Europe/Zagreb). Importing through the n8n interface can drop it, and then the 03:00 schedule runs in the instance timezone.
6. In `K015 Error handler` set the Telegram chat id in the node itself (it does not read `Config`). Publish the handler, then select it as the error workflow of the main workflow (an error workflow only runs when it is published).
7. Run `Manual run` with `dry_run` on, check the sheet, then switch `dry_run` off.

The test CSV has `age_days`, not dates. To seed the table, write `visit_date` as today minus `age_days` (empty stays empty) and use `ref`, `visitor_name`, `email`, `source`, `notes` as they are. There is no seeder workflow; the demo records were created with a script and the Airtable connector.

## Limitations

- Tested only with synthetic records (40 in the main test, plus two small sets of 20 for failure tests). No real data.
- Records on the same day with the same e-mail are not merged: the key is the Airtable record id.
- Free plan: 1,000 API calls per workspace per month and 1,000 records per base.
- A real `429` (rate limit) response was not tested; the retry path was tested with a `403` error from a wrong table name. A `429` means wait 30 seconds, which is what the retry does.
- Up to 10 records per delete request comes from an Airtable help article; the API reference does not state a number.
- The archive sheet keeps records forever. It has no retention rule. If the records are personal data, you must decide how long to keep the copy.
- The date field `visit_date` is the demo's own field. In a real base it can be a different field, or `CREATED_TIME()` in a formula (`createdTime` itself cannot be set when you create records, so the demo uses its own field).
- The daily trigger was not left running; only manual runs were tested.

## License

MIT (see `LICENSE`).
