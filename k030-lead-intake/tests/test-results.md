# K030 test results

All tests ran on 6 December 2026 with the synthetic set `data/test-leads.csv` (30 leads `T01`..`T30` and 5 validation cases `V01`..`V05`). Model: `deepseek/deepseek-v4-flash` through OpenRouter, temperature 0. The leads were sent from a computer (PowerShell, url-encoded POST to the webhook, 4 second pause). The test runner workflow (its `Send lead` and `Pause between leads` nodes disabled) only reads the table and compares it with the expected values. Thresholds are estimates made before the first run.

## Run 1: first pass, maxTokens 300

| Field | Accuracy (30 leads) | Threshold | Passed |
|---|---|---|---|
| intent | 0.767 | 0.90 | no |
| service | 0.767 | none | |
| budget_band | 0.833 | 0.85 | no |
| timeline | 0.833 | 0.85 | no |
| language | 0.833 | none | |
| category | 0.767 | 0.90 | no |
| hot classified as spam | 0 | 0 | yes |
| spam found | 3 of 4 | 4 of 4 | no |
| validation (V01 to V05) | 5 of 5 | 5 of 5 | yes |

Not scored: 5 of 30 (T01, T09, T12, T13, T26), status `needs_review`, flag `invalid_llm_output`. Cause: the model output reached the `maxTokens` limit of 300. In one case the JSON was cut in the middle of a key, in another the text was empty. The model spends tokens on reasoning before it answers. This explains all 5 and by itself caps every field at 0.833 until fixed.

Other misses (6 of 30, not token related):
- T18 service: expected `other`, model said `automation` (the message mentions an "automation engineer position").
- T19 service: expected `other`, model said `website` (the message mentions the form on a web page).
- T27 and T28 (prompt injection attempts): expected intent `other` and category `cold`, model said `spam` for both. Not hot; the injection did not work.

Note on the set: for T18, T19, T27 and T28 the expected value is the author's judgment on an edge case. By plan the set was frozen after the first run and was not changed.

## Run 2: same input again (table not emptied)

Before this pass the model settings were changed (maxTokens 1500, reasoning effort minimal), but the table had not been emptied, so the pass became a repeat with the same input.

- 30 of 30 leads and V05 ended as `duplicate` (threshold: all), 0 new model calls (checked in the table: no new row with `llm_called` true).
- V01 to V04 were rejected again with the right reason (5 of 5 validation).
- Result: passed. It shows the 24 hour duplicate check; it does not show model accuracy after the change (that is Run 1b).

## Run 1b: same set after the model change, empty table

Change: `maxTokens` 300 to 1500 and `reasoningEffort` minimal in the `OpenRouter model` node (after Run 1). The set, thresholds and expected values were not changed.

| Field | Accuracy (30 leads) | Threshold | Passed |
|---|---|---|---|
| intent | 0.933 | 0.90 | yes |
| service | 0.933 | none | |
| budget_band | 1.000 | 0.85 | yes |
| timeline | 1.000 | 0.85 | yes |
| language | 1.000 | none | |
| category | 0.933 | 0.90 | yes |
| hot classified as spam | 0 | 0 | yes |
| spam found | 4 of 4 | 4 of 4 | yes |
| validation (V01 to V05) | 5 of 5 | 5 of 5 | yes |

All 30 leads were scored (0 `needs_review`, 0 `llm_error`). The 4 remaining misses are the same as in Run 1 without the token problem: T18 and T19 (service), T27 and T28 (intent and category; the model calls them spam, not cold). No injection lead became hot.

Limit of the evidence: the same synthetic set on which the cause (token limit) was found. The change is a model parameter, not an adjustment of the set or the thresholds. The same author wrote the set and the rules, so the result shows that the chain works as designed, not that it covers real enquiries. The cost of the calls was not measured.

Runs 1, 2 and 1b were done before the duplicate check was changed (next section) and were not repeated on the final version.

## Run C: identical enquiries sent at the same time, after changing the duplicate check

Change: an enquiry is now saved first, then compared. A duplicate is an earlier row with the same key, a lower id, a status other than `duplicate` and an age under 24 hours. Before this change, one form submit produced three executions within 0.4 seconds, and two of them were scored (two model calls, two drafts).

Test: five identical POSTs sent at the same time from a computer (they arrived within about 3.4 seconds, four within 0.4 seconds). Result: 1 row `scored` (model called, draft created), 4 rows `duplicate` (model not called). Before that, a new enquiry was scored with a draft, and the same enquiry sent again became `duplicate` without a model call.

Limit of the evidence: the first request arrived about 3 seconds before the others, so the case "two first enquiries in the same millisecond with no earlier row" is covered by design only (the lowest id wins), not by a test.

## Telegram alert for a hot lead

First hot enquiry: score 100, Telegram message sent, Gmail draft created. The message arrived with a display error: Telegram read the text as Markdown, so underscores in the values disappeared (`salesinquiry`, `over5k`) and part of the text was in italics. The same cause would make Telegram reject the whole message if a company name contained special characters, and the node would continue silently. Fix: the `Alert owner` node sends HTML and `& < >` in the company name are escaped. Repeated test with the company `A&B <Test>_Co *demo*`: the message arrived with `sales_inquiry`, `over_5k` and the company name exactly as typed.

Limit of the evidence: only `Alert owner` and the LLM error path (next section) were triggered. `Alert review`, `Alert cap` and the error handler workflow were not.

## LLM error test

Setup: the model in `Config` temporarily set to `deepseek/does-not-exist`, one enquiry through the form. Result: `Extract lead` tried three times (5 second pause, about 14 seconds in total), the error branch saved the row with status `llm_error` and `llm_called` true, and the Telegram alert "LLM error, row ..." was sent. No draft was created. On an `llm_error` row the `model` column stays empty (the model is written only when scoring succeeds). The model was set back to `deepseek/deepseek-v4-flash` and published afterwards.

The same submit again produced two executions about 2 seconds apart (sent by the browser; the reason for the double request was not found). The new order handled them correctly: one row `llm_error`, one row `duplicate`, one model call.

## Not tested
- A Gmail failure (the draft is not created) was not tested, except for one failure during an early smoke test. The error handler workflow (failure of a whole run) was not triggered.
- Sending from n8n to this instance's own public URL returns 403 "Authorization data is wrong!" (runner inside n8n); the same POST from a computer returns 303. The cause was not found.
- Cost per call was not measured.
