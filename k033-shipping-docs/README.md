# K033: shipping documents from PDF to a checked Sheet (the model reads, the rules decide)

An n8n workflow that takes PDF shipping documents (bill of lading, air waybill, proof of delivery), lets a language model read the fields, and then lets fixed rules decide the status: check digits, links between documents, duplicates. Only the rules can set a row to `ok`; the model never does.

Everything here runs on **synthetic data**. It is a demo of the approach, not a tested solution for real freight documents (see Limitations).

## The problem

The scenario comes from a job post by a logistics company (platform and wording not quoted here): bills of lading, air waybills and proofs of delivery are processed manually.

## What it does

Form Trigger (upload of several PDFs) -> `Split files` (one item per PDF, sorted by file name) -> `Extract text` (Extract From File, PDF) -> `Check text` (no usable text layer ends the branch) -> `Extract fields` (LLM through OpenRouter, JSON out) -> `Parse output` -> `Read sheet` -> `Apply rules` (one Code node) -> `Save rows` (append, RAW).

Two steps have an error branch that writes a row: `Extract text` (damaged PDF, `extract_failed`) and `Extract fields` (model call failed, `llm_error`); a file without text gets its own row too (`no_text_layer`). `Read sheet` and the `Save` nodes have no error branch: if one of them fails, the execution stops with an error (see Limitations).

| Status | Meaning |
|---|---|
| `ok` | no rule raised a flag |
| `needs_review` | one or more flags (below); a person looks at the row |
| `duplicate` | same document type and number as an earlier row or an earlier file of the same run; `dup_of` holds the file name of the first copy |
| `error` | the PDF could not be read (`extract_failed`) or the model call failed (`llm_error`) |

| Flag | Cause |
|---|---|
| `no_text_layer` | the PDF has no text (scan or image); no OCR, the model is not called |
| `unknown_doc_type` | the model says the document is none of the three types |
| `invalid_llm_output` | the model reply is not usable JSON or has no valid type |
| `missing_<field>` | a required field is empty |
| `invalid_date`, `future_date` | the date is not a real date, or is in the future |
| `container_format`, `container_check_digit` | a container number fails ISO 6346 |
| `awb_format`, `awb_check_digit` | an air waybill number fails the mod 7 check |
| `invalid_condition` | a proof of delivery has a condition other than `clean` or `exception` (or none) |
| `invalid_locode`, `invalid_iata`, `invalid_weight`, `invalid_pieces`, `chargeable_lt_gross` | format and plausibility checks |
| `orphan_pod` | a proof of delivery refers to a B/L or AWB that is not in the Sheet or in the same run |
| `pieces_mismatch`, `condition_exception` | delivered pieces differ from the shipment, or the receiver noted an exception |

## The decision: the model reads, the rules decide

A language model reads documents of different layouts well, but it cannot be trusted with anything that has a right answer: it will read a wrong check digit just as confidently as a right one. So the model only fills a fixed JSON; the code after it checks what can be checked without guessing.

- **Container number (ISO 6346):** three owner letters, category letter U, J or Z, six digits and a check digit. Letters map to numbers 10 to 38 without the multiples of 11; each of the first ten characters is multiplied by 2 to the power of its position, the sum modulo 11 (a result of 10 counts as 0) must equal the check digit. Worked example CSQU3054383.
- **Air waybill number:** 3 prefix digits, 7 serial digits and a check digit equal to the serial number modulo 7. Worked example: serial 8114074 gives check digit 3.
- Sources for both rules: Wikipedia articles "ISO 6346" and "Air waybill", read on 19 Dec 2026. Both are secondary sources; the ISO and IATA texts were not opened, and the worked examples were checked by calculation. Check them against the standards before relying on this.
- **Link between documents:** a proof of delivery must name a B/L or AWB found in the Sheet or in the same batch; its piece count is compared with the shipment.
- **Duplicates:** same document type and number (for a proof of delivery: the reference number), not a file hash. The first copy wins; files are sorted by name, so the order is stable.

## Results on the synthetic set

15 PDFs (`data/sample-docs/`, expected values in `ground_truth.csv`): 4 bills of lading, 4 air waybills, 4 proofs of delivery in two layouts each, and three extra files (a duplicate, an image-only PDF, a packing list). Seven traps: wrong container check digit, wrong AWB check digit, a proof of delivery without a match, a proof of delivery with a piece shortfall, a duplicate, an image-only PDF, an unknown document type.

Run 1 (empty Sheet), model `deepseek/deepseek-v4-flash`: **86 of 88 fields correct (97.7 %)** (nine fields per document where the expected value exists: document number, reference number, shipper, consignee, origin, destination, pieces, gross weight, issue date; 13 text documents; container numbers, chargeable weight and condition are not scored); **all 7 traps ended as `needs_review` or `duplicate`**; **0 false `ok`**. Run 2 (same files): all 13 documents with a number became `duplicate`, no new `ok`. Error tests: a damaged PDF gives `error` / `extract_failed`; a non-existent model gives `error` / `llm_error`. Details, the two wrong fields and the invalid attempts: `tests/test-results.md`; expected rows: `sample-output/run1.csv`, `sample-output/run2.csv`.

One result matters for how to read the numbers: the model read the date `03/12/2026` as 12 March (month first) instead of 3 December (day first), and the row was `ok`, because the date is valid. The rules guard against what a reader can get wrong in a checkable way, not against everything. For real documents, a rule that needs the sender's date format, or a human review of the dates, is still required.

Because the rules and the test data were written together, this shows that the workflow works as designed. It does not show that it covers what real carriers send.

## Limitations

- Synthetic data only; two layouts per document type. A real client's documents need their own sample set and prompt checks.
- Only PDFs with a text layer. Scans are stored as `needs_review` (`no_text_layer`); there is no OCR.
- The text of every document goes to OpenRouter and the chosen model. With real documents, use your own key and check the data processing terms first. Document text is untrusted: the prompt tells the model to ignore instructions inside it, and the output is only parsed as JSON, but this was not tested against prompt injection.
- The same input at temperature 0 did not give identical output in two runs (one field differed), so results can vary between runs.
- A document without a number (packing list, scan) has no key, so a resend is processed again and cannot be recognized as a duplicate.
- Two proofs of delivery for the same shipment (partial deliveries) count as duplicates, because the key is the reference number.
- A duplicate still costs a model call: the number is only known after reading.
- Run 2 and the error tests were started from the n8n editor through the test URL of the form. The workflow was never published and never ran from a trigger in production.
- The exported JSON was built from the same code files as the tested workflow and was not imported into a clean instance. After a UI import, set the workflow timezone to `Europe/Zagreb` yourself (the import does not carry it).
- Rows are appended in one run. Two overlapping executions writing at the same time were not tested. A failed append in `Save rows` stops the execution with an error and writes nothing; failed appends in the error branches were not tested.
- The four `Save` nodes write to the same tab from parallel branches of one execution, so the order of rows is not defined, and simultaneous writes were not tested.
- The file name of an `llm_error` row comes from the error item itself (n8n passes the input item on the error output). It was tested with three files whose calls all failed (three different names, all correct); a mixed batch where some calls succeed and some fail was not tested, because it cannot be produced reliably.
- A submission without any PDF stops in `Split files`; this was not run.
- Rows with `error` are ignored when looking for duplicates, so a retry after an error is processed again.
- The `future_date` check compares with the current date.
- The form is public once the workflow is published, and uploaded files and extracted text stay in the n8n execution log.

## How to import

1. Create a Google Sheet with a tab named `documents` and this header row: `processed_at, file_name, doc_type, doc_number, reference_number, shipper, consignee, origin, destination, pieces, gross_weight_kg, issue_date, status, flags, dup_of, llm_model`.
2. In n8n: Workflows, Import from file, choose `workflow/k033-shipping-docs.json`.
3. Connect the credentials (below), and in every Google Sheets node choose your spreadsheet (the export holds the placeholder `YOUR_SHEET_ID`).
4. Set the workflow timezone to `Europe/Zagreb` (Settings).
5. Open the workflow, click Execute workflow, open the form test URL and upload PDFs. The synthetic set is in `data/sample-docs/`; `data/generate_synthetic.py` regenerates it (needs Microsoft Edge, no extra Python packages).

## Credentials (no values in this repository)

- Google Sheets OAuth2 (read and append).
- OpenRouter API key. The model is set in two places and they must match: the `OpenRouter model` node and the constant `MODEL` in `code/parse_output.js` (it only fills the `llm_model` column).

## Cost to run

A full run of the 15 files is 14 model calls, about 13,000 tokens. At the listed OpenRouter price of the model (0.07 USD per million input and 0.14 USD per million output tokens, 20 Dec 2026; other providers of the same model cost more) that is roughly 0.001 to 0.003 USD. The real billing was not checked. Google Sheets and n8n have their own limits and costs.

## Files

- `workflow/k033-shipping-docs.json`: the workflow export (placeholders for credentials and sheet id); `workflow/build_export.py` rebuilds it from `code/`.
- `code/`: the Code node sources (`split_files.js`, `check_text.js`, `parse_output.js`, `apply_rules.js`) and the model prompt (`extract_fields_prompt.txt`).
- `data/`: the generator, the 15 sample PDFs, `ground_truth.csv`, `perfect_parse.json` (a fixture for the offline rules test).
- `tests/`: `rules.test.js` (offline, `node tests/rules.test.js`), `compare_results.py`, `corrupt.pdf`, `test-results.md`.
- `sample-output/`: Sheet exports of Run 1 and Run 2.

## Files that go into the repository

Exactly these (what git tracks; checked with a search for local paths, user names and instance ids, which found none): `LICENSE`, `README.md`, `code/` (4 `.js` files and `extract_fields_prompt.txt`), `data/generate_synthetic.py`, `data/.gitignore`, `data/sample-docs/` (the 15 PDFs `awb_01` to `awb_04`, `bol_01` to `bol_05`, `notext_01`, `other_01`, `pod_01` to `pod_04`, plus `ground_truth.csv`, `perfect_parse.json` and `.gitignore`), `sample-output/run1.csv`, `sample-output/run2.csv`, `tests/` (`compare_results.py`, `corrupt.pdf`, `rules.test.js`, `test-results.md`), `workflow/build_export.py`, `workflow/k033-shipping-docs.json`.

Not for the repository: `data/_work/` and any `.html` or `.png` next to the PDFs. The generator writes them while building the PDFs and they contain absolute local paths (absolute local file paths); both folders have a `.gitignore` for them.

MIT license, see `LICENSE`.
