# K030: website contact form to scored leads (extract with an LLM, score with rules, draft a reply)

An n8n workflow that receives a contact form submission on a webhook, stores it in an n8n Data Table, lets a small LLM extract a few fields from the free text, scores the lead with fixed rules in a Code node, alerts the owner on Telegram for hot leads and creates a Gmail **draft** reply. It never sends an e-mail to the person who wrote the form.

Everything here runs on **synthetic data**. It is a demo of the automation, not a tested solution for real inquiries (see Limitations).

## The problem

The scenario comes from a freelance job post (platform and wording not quoted here): a company wants to handle the inquiries from its website form automatically. This build covers capturing, rating, storing and drafting a reply; automatic sending and SMS are left out on purpose.

## What it does

HTML form (POST) -> Webhook -> `Config` -> `Validate input` -> immediate 303 redirect to a thank-you page -> `Dedup key` (SHA-256 of e-mail + message) -> save the row (`received`) -> look up earlier rows with the same key and today's LLM calls -> LLM `Extract lead` -> `Parse and score` -> update the row -> Telegram alert for `hot`, draft for `hot` and `warm`.

The visitor is redirected before the LLM runs, so the form never waits for it.

**The decision this build is about: the LLM only extracts fields; the rules decide.** The model returns `intent`, `service`, `budget_band`, `timeline`, `language` and `injection_suspected` from a fixed list of values. The score and the category (`hot`, `warm`, `cold`, `spam`) are computed in a Code node from those values:

- intent: `sales_inquiry` 40, `partnership` 15, others 0
- budget band: `over_5k` 30, `1k_5k` 20, `under_1k` 5, `unknown` 5
- timeline: `urgent` 20, `1_3_months` 10, `later` 0, `unknown` 5
- service `automation` or `integration`: +10
- 70 or more = `hot`, 40 to 69 = `warm`, below 40 = `cold`; `job_application` and `support` are always `cold`; `spam` intent is `spam` with score 0
- if the message looks like a prompt injection (the model says so, or a phrase list matches), a `hot` lead is lowered to `warm` and the flag `injection_suspected` is set

The thresholds are estimates, not tuned values.

| Status | Meaning |
|---|---|
| `scored` | the model output passed validation and the rules assigned a category |
| `needs_review` | the model output was not valid JSON or had a value outside the allowed list (`invalid_llm_output`); no category |
| `llm_error` | the model call failed after 3 tries |
| `rejected` | input failed validation (`missing_email`, `invalid_email`, `message_too_short`, `message_too_long`) |
| `spam_honeypot` | the hidden form field was filled in (the visitor still gets the thank-you page) |
| `duplicate` | same e-mail + message already stored in the last 24 hours; no LLM call |
| `capped` | the daily LLM call limit (`daily_llm_cap` in `Config`, default 100) is reached; the row is saved but not scored |

Replies are **drafts only**: `hot` and `warm` leads get a fixed template (no LLM-written text) with placeholders `[slot 1]`, `[slot 2]` and `[Your name]`. A person edits and sends.

## Results on the synthetic set

Run 1 on the 30 test leads missed the accuracy thresholds and the spam threshold: 5 of 30 model outputs were cut at the 300-token limit I had set (the model reasons before it answers) and ended as `needs_review`. After raising the limit to 1500 tokens and setting the reasoning effort to minimal, the same set, thresholds and expected values gave:

| Field | Accuracy (30 leads) | Threshold (an estimate) |
|---|---|---|
| intent | 0.933 | 0.90 |
| budget band | 1.000 | 0.85 |
| timeline | 1.000 | 0.85 |
| category | 0.933 | 0.90 |

Spam found 4 of 4, no hot lead classified as spam, validation cases 5 of 5. A repeat pass with the same input (made before the duplicate check was changed) made 0 new model calls and recorded all 30 as duplicates. These runs were made before the duplicate check described below was changed and were not repeated on the final version. The remaining misses: two `service` values (T18, T19) and two prompt-injection leads (T27, T28) that the model called spam instead of cold; none became hot. Details and the first failed run: `tests/test-results.md`.

## Limitations

- Synthetic data only. The test messages and the rules were written together, so a pass shows that the workflow works as designed, not that it handles real inquiries.
- The webhook has no authentication and no CAPTCHA. Protection is limited to a hidden field, length limits, duplicate check and a daily cap on LLM calls. A public form needs more.
- Form submissions contain personal data. The data goes to the LLM provider you choose (here through OpenRouter; the provider behind the model may be outside the EU). Check data processing terms and privacy notice before using real data.
- The duplicate check is insert-first: every valid submission is stored at once, then compared with earlier rows that have the same key (lower id, not itself a duplicate, under 24 hours old). Tested with five identical submissions sent in parallel: one was scored (one model call, one draft), four became duplicates. Not tested: two identical first submissions arriving in the same millisecond with no earlier row. By design the lowest id wins, but this is an ordering, not a lock, and the daily cap on model calls can still be slightly exceeded under concurrency. Before this change one form submit produced three requests 0.4 s apart and two of them were scored; the cause of the repeated request was not found.
- The duplicate check compares the e-mail and the normalized message; a changed message is a new lead.
- The score is only as good as the extracted fields; budget wording in free text is the weakest point.
- Execution logs in n8n keep the submitted text.
- The company name goes into the Telegram alert, and the form name goes into the draft text without cleaning. The e-mail check allows a line break inside the address (the address goes into the Gmail draft only; not tested with such input).
- `Alert cap` sends a Telegram message for every lead received after the cap is reached, which can flood the chat.
- The Data Table nodes have no error branch; a failure there is only caught by the error workflow. If `Config` or `Validate input` fail, the visitor gets no redirect.
- The LLM error path, the hot-lead alert and the draft were tested; `Alert review`, `Alert cap` and the error workflow were not triggered. Cost per call was not measured.
- The Gmail draft needs a Gmail credential; an OAuth app in Testing mode has refresh tokens that expire after 7 days.
- After a UI import, set the workflow timezone yourself (the import does not carry it) and set the error workflow in the workflow settings.

## Cost to run

One model call per scored lead (a few hundred tokens). The model used here, `deepseek/deepseek-v4-flash` on OpenRouter, listed prices from about 0.03 USD per million input tokens on 6 December 2026, and some providers behind it charged more. The real cost of the test runs was not measured. n8n, the Data Table and the form page need your own hosting; the Gmail and Telegram nodes are free to use. The daily cap (`daily_llm_cap`, default 100) limits the number of model calls per day.

## How to use it

1. Create a Data Table `k030_leads` with these columns: `ref, received_at, received_date, name, email, company, message, dedup_key, status, reject_reason, intent, service, budget_band, timeline, language` (strings), `score` (number), `category, flags` (strings), `llm_called` (boolean), `model, draft_status, execution_id` (strings).
2. Import the three workflow JSON files from `workflows/`. They contain placeholders instead of real values; replace every `YOUR_...` and `YOUR-...` value: the Data Table id (`YOUR_DATA_TABLE_ID`, in the Data Table nodes), the OpenRouter, Telegram and Gmail credentials, `errorWorkflow` in the settings of the intake workflow (`YOUR_ERROR_WORKFLOW_ID`, the imported error handler; it must be published first), and the webhook URL in the test runner.
3. In `Config` set `thanks_url`, `error_url`, `telegram_chat_id`, `daily_llm_cap` and `model`. In the error workflow set the chat id (`YOUR_TELEGRAM_CHAT_ID`). Set the workflow timezone and publish both workflows.
4. Point the form (`action`, method POST, url-encoded) at the webhook URL. To run the test, send the leads from `data/test-leads.csv` to the webhook (a PowerShell loop with a 4 second pause was used here; the exported `Pause between leads` node waits 3 seconds and is disabled, because the runner could not call this instance's own public URL: it got 403). The test runner workflow only reads the table afterwards and compares it with the expected values; its `Send lead` and `Pause` nodes are exported **disabled**, and `run_number` selects which pass it evaluates (1 = first row per `ref`, 2 = last row per `ref`; the table must be empty before pass 1).

## Files

- `data/test-leads.csv` the 30 synthetic leads and 5 validation cases with expected values (`exp_*` columns)
- `workflows/` n8n exports (placeholders for IDs, URLs and the chat id): `K030 Lead intake.json`, `K030 Error handler.json`, `K030 Test runner.json`
- `web/` the form page, thank-you page, error page and a Dockerfile (nginx) to host them; replace the `{{N8N_WEBHOOK_URL}}` placeholder in `index.html` (and in the Dockerfile copy) with your webhook URL
- `tests/test-results.md` what was run and what it showed (first failed run, fix, duplicate and error tests)

MIT license, see `LICENSE`.
