# K012 test results (v0.4)

Synthetic data only. Final runs on 25 Dec 2026 on one n8n instance; the workflow was never published. Ground truth: `data/ground_truth.csv` (17 cases, frozen on 21 Dec 2026 and not changed since). v0.3 (24 Dec) saves the items of every order, writes to the Sheet in a different way and shows the customer an honest last page. v0.4 (25 Dec) changes one thing: a valid quantity goes to `order_lines` as a number and not as text. The rules for a single order are the same as in v0.2.

## Threshold (set in the plan before the run)

100 % of cases with the right status and flags; 0 PDFs for invalid orders; Run 2 (the same set again) without any new `ok`. The rules are deterministic, so a lower result would mean a bug, not noise.

## Final version

| Test | Result |
|---|---|
| Rules outside n8n (`node tests/rules.test.js`) | 386 of 386 checks pass |
| Run 1 (executions 644 to 660): 17 cases | **17 of 17 correct** (status, flags, item count, quantity, PDF yes or no, item rows); 7 `ok` (6 valid orders and the first of the duplicate pair), 10 `needs_review`; **7 PDFs, 0 PDFs for non-ok rows**; 31 item rows, exactly what was sent, also for the flagged orders |
| Run 2 (661 to 677): the same payloads again, within 10 minutes | **17 of 17 as expected**: every order with items is `needs_review` with `possible_duplicate` added to its Run 1 flags, **0 `ok`, 0 new PDFs**, 31 item rows; the order without items is not a duplicate (no item signature) |
| Type of the quantity cells, read from the Sheet after both runs | whole numbers from 1 (also 501, over the limit) are numbers; `0`, `-3` and `2.5` are text; the missing quantity is an empty cell |
| A value added to the lists (678) | `teal` added to the `color` column of `lookups`: page 2 offered it in the browser without any change to the workflow; an order with it was `ok`, with a PDF, one item row and the quantity 11 as a number; page "Order received" |
| Two identical orders sent at the same moment (642 and 643, on v0.3) | **both `ok`, two PDFs.** The duplicate check does not catch this; see Limitations in the README |

Comparison: `python tests/compare_results.py sample-output/run1.csv --lines sample-output/run1_lines.csv` and `python tests/compare_results.py sample-output/run2.csv --lines sample-output/run2_lines.csv --run2`.

The tests below ran on v0.3 on 24 Dec 2026 and were not repeated. After them one comment in the `Check duplicate` code and, in v0.4, the quantity in `Expand lines` changed. Run 1 and Run 2 had the same results on v0.3 (608 to 641).

| Test | Result |
|---|---|
| Browser, both pages, flagged order (577) | an incomplete item 4 and an empty quantity in item 2: `needs_review` with `partial_item@L4;qty_invalid@L2`, items 1, 2 and 4 saved, page "Order sent for review" |
| Browser, both pages, valid order at 375 px width, item 2 left empty, **double click** on the submit button (607) | one order, one PDF, items 1 and 3 in the Sheet and in rows 1 and 3 of the PDF; page "Order received" |
| Formula text in item values (594) | `=1+1`, `=2+2` and a `=HYPERLINK(...)` stay text in the Sheet; the order is flagged |
| 8 different orders within seconds of each other (595 to 602) | 8 of 8 order rows, 16 of 16 item rows |
| Wrong template id in `Copy template`, valid order (603) | status `error`, flag `pdf_failed`, both items saved, page "Order sent for review" |
| Order row cannot be written (604) | 5 tries, then page "Your order was not saved" with the order ID; no row |
| `orders` cannot be read and items cannot be written (605) | row `needs_review` with `duplicate_check_failed`; page "Your order is incomplete on our side" |
| `lookups` cannot be read (606) | page "The order form is not available right now"; no row |

The broken steps were set up by changing one node temporarily and were restored afterwards.

## Tested on v0.2 only (21 Dec 2026)

| Test | Result |
|---|---|
| Dynamic lookups (535 and 536) | value `magenta` added to the `color` column of `lookups`: page 2 offered it without any change to the workflow and an order with it was `ok`; after the value was removed, the next page 2 no longer offered it. Adding a value was repeated on v0.4 (above); removing one was not |

## What failed on the way

- **Lost rows (v0.3, first attempt at Run 1, 578 to 593; discarded).** Three orders sent at almost the same time through the Google Sheets append node (with `useAppend`): one order had no row in `orders` (589), another lost its first item (587), and the node reported success. A third order (590) hit the read quota and ended on "not available right now"; the 17th case was not sent. The write nodes were replaced with HTTP Request nodes (`values:append`, `INSERT_ROWS`), and Run 1 was repeated from the start.
- **The same kind of loss was seen on 21 Dec 2026** in the runs before v0.2: 3 of 14 orders according to the build notes with the default write mode, and one order (508) in a burst of nine within about 8 seconds with `useAppend`. It was not fixed then.
- **Quota.** Five executions of the v0.2 Run 2 (566 to 570) failed on the Google Sheets read quota (60 reads per minute) and were sent again by hand. A real order would have been lost without a row. In v0.3 the customer gets a page that says what happened, or the order goes to review.
- **v0.2 did not save the items of flagged orders** and had no last page for them. This was found in a review, not by the tests.
- **The form sends an empty number field as `0`.** The first browser order (533) came back with `partial_item` for items 2 to 5, because unused items arrived as empty drop-downs plus quantity `0`. The rule now treats such an item as empty. The connector never showed this because it sends only the fields it is given.

## How the runs were started

A form with a second page cannot be completed through the n8n connector (the execution waits for a browser on page 2). For Run 1, Run 2 and the tests 594 to 606, `Order items` was **disabled temporarily** and all fields were sent to the trigger; this tests every other node. Fields that are empty in `data/orders/*.json` were left out of the call. The orders were sent in groups of up to four; the second order of the duplicate pair was sent after the first one was in the Sheet. The second page was tested separately in a browser (577 and 607 on v0.3, 678 on v0.4) and is enabled in the final version.

## Not tested

Production use (trigger from a published form), import into a clean n8n instance, a real phone, more than 8 orders at once, failures of `Fill template`, `Export PDF` and `Upload PDF` (only `Copy template` was broken on purpose; the others share the same error branch), a retry after a write that Google saved but did not confirm, adding a new attribute, and a lookups value that contains a comma or a leading `=`.
