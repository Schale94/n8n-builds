# K033 test results (synthetic set, 20 Dec 2026)

Set: 15 PDFs in `data/sample-docs/` (expected values in `ground_truth.csv`): 4 bills of lading (BOL), 4 air waybills (AWB), 4 proofs of delivery (POD), each type in two layouts, plus 3 extra traps: a duplicate BOL under another file name, an image-only PDF, a packing list (unknown type). Seven traps in total (see README). Text PDFs go to the model, 14 of 15 files; the image-only PDF never reaches it.

Model: `deepseek/deepseek-v4-flash` via OpenRouter, temperature 0, max 1500 tokens, reasoning effort minimal. Runs were started by hand from the n8n editor (test URL of the form; the workflow was never published). Compare script: `python tests/compare_results.py sample-output/run1.csv`.

## Valid runs

### Run 1 (execution 474, empty Sheet): thresholds passed

| Check | Result | Threshold |
|---|---|---|
| Field accuracy on the 13 text documents (BOL 40/40, AWB 31/32, POD 15/16) | **86 of 88 = 97.7 %** | at least 95 % |
| The 7 traps end as `needs_review` or `duplicate` | **7 of 7** | 7 of 7 |
| False `ok` (status ok although the expected status is not ok) | **0** | 0 |
| Status matrix (expected, got) | ok/ok 8, needs_review/needs_review 6, duplicate/duplicate 1 | |

The traps and their flags: container with a wrong check digit (`container_check_digit`), AWB with a wrong check digit (`awb_check_digit`), POD without a matching document (`orphan_pod`), POD with 94 of 96 pieces (`pieces_mismatch`, `condition_exception`), duplicate BOL (`duplicate`, `dup_of` = the first file), image-only PDF (`no_text_layer`, no model call), packing list (`unknown_doc_type`).

The two wrong fields:
- `awb_02.pdf`: the document shows the date `03/12/2026` (3 December). The model returned `2026-03-12`. The row ended as `ok`: the date is valid and in the past, so no rule fires. **This is an `ok` row with a wrong value** (the rules check the status of what was read, not whether it was read correctly). The prompt was not changed, because the thresholds passed and the set is not tuned after the test.
- `pod_03.pdf`: the receiver was returned as `L. Sample`, without the company in brackets. The row is `needs_review` anyway (not an `ok` row).

### Run 2 (execution 475, same 15 files, Sheet from Run 1 kept): passed

All 13 documents that have a document number (or a reference for a POD) were written as `duplicate`, with `dup_of` pointing to the Run 1 row (for the duplicate BOL, to `bol_01.pdf`). No new `ok`. The packing list (`unknown_doc_type`) and the image-only PDF (`no_text_layer`) were `needs_review` again, as expected: they have no key, so they cannot be recognized as duplicates (known limitation). Run 2 still calls the model for every text file, because the duplicate decision needs the extracted number. In Run 2 the model returned the receiver of `pod_03.pdf` with the company, so the same input at temperature 0 did not give the same output as in Run 1.

### Error tests

| Test | Execution | Result |
|---|---|---|
| (a) `tests/corrupt.pdf` (random bytes) | 476 | row with `status=error`, `flags=extract_failed`, no model call |
| (b) model temporarily set to a non-existent id, `bol_01.pdf` | 477 | row with `status=error`, `flags=llm_error`, file name correct; the model was set back to `deepseek/deepseek-v4-flash` afterwards |
| (c) three files (`bol_01`, `awb_01`, `pod_01`), model temporarily non-existent, after `Row LLM error` was changed to take the file name only from the item | 478 | three rows `error` / `llm_error` with three different, correct file names; model set back afterwards. A mixed batch (some calls succeed, some fail) was not tested. |

Empty or invalid input: the form field is required (not tried without a file), a damaged PDF is covered by test (a), and invalid model output (not JSON), an empty Sheet and an empty batch are covered only by the offline rules test (`invalid_llm_output` gives `needs_review`), not by a run in n8n. The case of a submission without any PDF (error `No PDF files in submission` in `Split files`) was not run.

## Rules test without the model

`node tests/rules.test.js` runs `code/apply_rules.js` with a "perfect reader" fixture (`data/sample-docs/perfect_parse.json`): 26 of 26 checks pass (the worked examples CSQU3054383 and 811-81140743, the expected status of the 14 documents that reach the rules (`notext_01.pdf` is skipped there: `no_text_layer` was only checked in the n8n runs), Run 2 behaviour, empty and invalid input).

## Invalid attempts (not counted, workflow defects found by running)

| Execution | What went wrong |
|---|---|
| 471 | Image-only PDF in the set: file names were attached to the wrong rows after the file without text (index shift in `Parse output`); `Save no text` failed because the column mapping had no schema. |
| 472, 473 | Same defects again: my first fixes (through `setNodeParameter`) wrote to the wrong path and never took effect, and in 472 the editor still had the old version. Fixed with `updateNodeParameters`: `Parse output` now reads the file names from the subset of items that have text; the error rows are shaped by Set nodes and saved with automatic column mapping. |

The rows of these attempts were cleared from the Sheet before Run 1. Smoke test (one document, `bol_01.pdf`, execution 470): row `ok`, 556 tokens in, 729 out.

## Cost

About 71 model calls in total (smoke 1, five full runs of 14 calls, one failed call series in test b). A full run used about 13,000 tokens (n8n showed 13,161 tokens for one of the first attempts). With the listed price on the OpenRouter model page (0.07 USD in, 0.14 USD out per million tokens, 20 Dec 2026; some providers charge up to 0.21 and 0.56) a full run is roughly 0.001 to 0.003 USD. The actual billing in the OpenRouter dashboard was not checked.
