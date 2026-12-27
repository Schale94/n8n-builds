# K012: an online order form instead of a paper form (lookup lists in a Sheet, rules check the order before the PDF)

An n8n workflow for a very small wholesaler that takes orders on paper forms. A reseller fills in an online form (customer and delivery on page 1; up to 5 items on page 2, each item six attributes chosen from drop-down lists plus a quantity). The drop-down lists come from a `lookups` tab in a Google Sheet, so the company changes them without touching the workflow. Fixed rules check the order, the workflow gives it an ID and writes one row per item with that ID to the Sheet. Orders that pass the rules also get a PDF production order made from a Google Docs template. No language model is involved.

Everything here runs on **synthetic data** (SAMPLE customers, @example.com addresses, made-up lookup values). It is a demo of the approach, not a tested solution for a real company (see Limitations).

## The problem

A post on a small-business forum (platform and wording not quoted here): a helper for a very small wholesale company wants to replace the paper order form with an online one. No payment, sales to existing resellers, orders arrive in a messy way, the company has no website, and it needs something it can keep running without much IT knowledge. Lookup tables should fill the drop-down lists; the customer builds each item from the same six attributes; each item becomes a row with the order ID; a printout helps track production. The post did not fix a form tool (the helper had looked at one whose subform feature is behind a paywall); this build uses the n8n Form Trigger, which is our choice. The quantity per item is our addition for wholesale.

## What it does

`Order form` (Form Trigger, page 1: company, e-mail, phone, delivery date, note) -> `Read lookups` (Sheets) -> `Build item fields` (Code: the JSON definition of page 2) -> `Order items` (Form page defined by that JSON: items 1 to 5, six drop-downs each plus a quantity; item 1 is required) -> `Validate order` (Code, the rules) -> `Read recent orders` -> `Check duplicate` -> `Is valid?`

- Valid: `Build template data` -> `Copy template` (Drive) -> `Fill template` (Docs `batchUpdate`, replaces the `{{...}}` markers) -> `Export PDF` -> `Upload PDF` (Drive folder, `PO-<order_id>.pdf`) -> `Save order` (status `ok` with the PDF link).
- Not valid: `Save review row` writes the order to `orders` with status `needs_review` and the flags. No PDF.
- `Copy template`, `Fill template`, `Export PDF` and `Upload PDF` have an error output to `Save error row` (status `error`, flag `pdf_failed`).
- **All three then save the items:** `Has items?` -> `Expand lines` -> `Save lines` (`order_lines`, one row per item, **the order ID on every row**) -> `Done`. Items of a flagged order are written exactly as they were sent, also incomplete ones, so the person who reviews the order sees what was ordered.

The customer always gets a page that says what happened:

| Page | When |
|---|---|
| "Order received" with the order ID | status `ok`, order and items saved |
| "Order sent for review" with the order ID; says that the order is **not accepted yet** and that a person will check it | status `needs_review` or `error`, order and items saved |
| "Your order was not saved", asks the customer to contact the company | the `orders` row could not be written |
| "Your order is incomplete on our side", asks the customer to contact the company | the `orders` row is there, the item rows could not be written |
| "The order form is not available right now" | the `lookups` tab could not be read, or one of its columns has no value |

**Order ID:** `ORD-<yyyymmdd>-<n8n execution id>`, unique within one n8n instance without reading the Sheet. A running number per day would need locking and is not done.

**Item number:** `line_no` in `order_lines`, the number in the flags (`partial_item@L3`) and the row in the PDF are all the item number on the form. If the customer leaves item 2 empty, the numbers are 1 and 3.

| Status | Meaning |
|---|---|
| `ok` | no rule raised a flag; the PDF was made |
| `needs_review` | one or more flags; a person looks at the row; no PDF |
| `error` | a Docs or Drive step failed (`pdf_failed`); there is no PDF link |

| Flag | Cause |
|---|---|
| `no_items` | no item was filled in |
| `partial_item@L<n>` | item n has some fields filled and some empty |
| `qty_invalid@L<n>` | quantity is not a whole number of at least 1 (also when the quantity was left empty, see Limitations) |
| `qty_over_limit@L<n>` | quantity above 500 (`MAX_QTY` in `code/validate_order.js`) |
| `value_not_in_lookups@L<n>` | an attribute value is not in the `lookups` tab (also protects against a direct call and against a list change between opening and sending the form) |
| `delivery_date_past` / `delivery_date_invalid` | the date is before today (Europe/Zagreb) or not a real date |
| `formula_like_text` | company or note starts with `=`, `+`, `-` or `@` |
| `possible_duplicate` | same e-mail and same items as an order in the last 10 minutes |
| `duplicate_check_failed` | the `orders` tab could not be read, so nobody knows whether this is a duplicate |

`total_qty` counts only valid quantities. Everything is written to the Sheet with `RAW`, so text like `=SUM(1,1)` in a note or an item stays text. In `order_lines` a quantity that is a whole number of at least 1 is written as a number, so `SUM` works on it; any other quantity stays the text that was sent.

## The `lookups` tab

One column per attribute, the column header is the attribute name, the rows are the allowed values (columns may have different lengths). The six attributes (`item_type, size, color, material, finish, packaging`) are fixed in the code; their values are free. Add or remove a value in the Sheet and the next time someone opens page 2 the drop-down list is different; the workflow is not touched. The sample content is in `data/lookups.csv`.

## The decision: rules check the order before anything is made

The person filling the form is an outside customer, not the owner. So the order is checked before a PDF exists: a PDF with a quantity of 0 or a value that is no longer offered can reach the production floor, a row marked `needs_review` waits for a person. The check is plain code (`code/validate_order.js`), not a model, so the same order always gets the same answer. The same code runs in the workflow and in the offline test (`node tests/rules.test.js`).

Sending the same order twice is flagged, not silently merged: a customer clicking twice and a customer who really wants two identical orders look the same, and only a person can tell.

## Results on the synthetic set

17 cases (`data/orders/`, expected values in `data/ground_truth.csv`): 6 valid orders (1 to 5 items, and one with an empty item in the middle), 9 orders with one problem each (no items, a partial item, quantity 0, negative, decimal, over the limit, a value not in the lookups, a past delivery date, a note starting with `=`) and one more valid order that is sent twice.

Run 1: **17 of 17 correct**: 7 `ok` with a PDF, 10 `needs_review`, **0 PDFs for orders that were not `ok`**. Run 2 (same set again within 10 minutes): **17 of 17 as expected, no new `ok`, no new PDFs**. In both runs every order has exactly the item rows that were sent, flagged orders included.

These are the runs on the final version (v0.4, 25 Dec 2026). **An attempt on 24 Dec 2026 failed** (lost rows, see Limitations) and led to a different way of writing to the Sheet. Failures, broken-step tests, the browser tests and what was not tested: `tests/test-results.md`. Sheet exports: `sample-output/`.

Because the rules and the test data were written together, this shows that the workflow works as designed. It does not show that it covers what a real company needs.

## Limitations

**The form and the rules**

- Synthetic lookup values, six fixed attributes. Changing **values** needs no change in the workflow. Adding, removing or renaming an **attribute** does: `ATTRS` in four Code nodes (`Build item fields`, `Validate order`, `Build template data`, `Expand lines`), the headers of the `lookups` and `order_lines` tabs, and the table and markers in the Docs template.
- The field names of page 1 (`Company`, `Email`, `Phone`, `Delivery date`, `Note`) and of page 2 (`Item <n> <attribute>`, `Item <n> qty`) are keys in the code. Renaming a field in the form without changing `code/validate_order.js` breaks the order.
- **Up to 5 items per order.** The post asks for no limit; unlimited items would need a form that loops over pages.
- The drop-downs are the same for every item and every attribute is required for an item; there are no dependencies between attributes (a value that makes no sense with another one is not caught).
- **Page 2 is defined by a JSON that a Code node builds.** Built on n8n 2.45.x (the exact version was not checked during the tests). A later version may change this JSON format.
- **The form sends an empty number field as `0`.** An item with no attributes and a quantity of 0 is treated as unused, so an item that only has a quantity of 0 is silently ignored. An item with attributes and an empty quantity gets `qty_invalid`, not `partial_item`.
- A company name that holds a marker of the template, such as `{{note}}`, gets that marker replaced in the PDF. The Sheet keeps the text as it was sent.
- Tested in a browser at a mobile width (emulation), not on a real phone; page 2 is one long column of 35 fields.

**Duplicates**

- **Two identical orders sent at the same moment both become `ok`.** The check reads the Sheet before the order is written, and the PDF is made in between. In the test, two identical orders sent together gave two `ok` rows and two PDFs. A double click on the button in one browser gave one order.
- The check also stops legitimate orders. If a customer corrects only the date or the note and sends the same items again within 10 minutes, or sends the order again after `pdf_failed`, the order is flagged `possible_duplicate` and waits for a person.
- It compares the last 10 minutes only, but reads the whole `orders` tab each time.

**Writing to the Sheet**

- **Do not replace the write nodes with the Google Sheets append node without a test.** With that node, orders sent at almost the same time lost rows while the node reported success. The four write nodes are therefore HTTP Request nodes that call `values:append` with `insertDataOption=INSERT_ROWS`. With them, 8 orders sent within seconds of each other gave 8 of 8 order rows and 16 of 16 item rows. That is one test, not a guarantee for a high load.
- **A sum over the whole `qty` column of `order_lines` also counts orders that wait for review**, repeated ones included. Look up the status in the `orders` tab before you add quantities up.
- They write by **column position**. The columns of `orders` and `order_lines` must stay in the order given below; do not insert or move columns.
- Writes are tried 5 times, 5 seconds apart. If Google saved a row but the answer got lost, a retry can write the row twice.
- If only the item rows fail, `orders` has the order without its items. The customer is asked to contact the company; the row in `orders` keeps its status, also `ok`, and is not marked. If the `orders` row itself fails after the PDF was made, the PDF stays in Drive without a row.
- **The company gets no alert about any of this.** A failed write ends on a page for the customer, and the execution does not count as failed in n8n. Add a notification on `Order not saved` and `Items not saved` before real use.
- The Sheets API allows 60 reads per minute per user. The two read nodes are not retried: above the limit a new customer sees "not available right now", and an order that is already filled in goes to review with `duplicate_check_failed`.

**Everything else**

- Run 1, Run 2 and the broken-step tests were started through the n8n connector with page 2 disabled temporarily (a second page cannot be completed through the connector); page 2 was tested separately in a browser. The workflow was never published.
- **The export is not identical to the workflow that was tested.** Both have the same nodes, code, parameters and connections (compared by script), but the export has placeholders instead of ids and credentials and no webhook ids, and the tested copy has some inactive retry settings on the two read nodes and an instance setting for the connector. The export was not imported into a clean n8n instance.
- Each order leaves a copy of the Docs template in the Drive folder next to the PDF; they are not deleted.
- The form is public once the workflow is published; anyone with the link can create rows and PDFs. No spam protection.
- No confirmation e-mail to the customer, no message to the company, no status tracking, no prices (all "next").

## How to import

1. Create a Google Sheet with three tabs, with the columns in exactly this order. `lookups`: the header row `item_type, size, color, material, finish, packaging` and the values from `data/lookups.csv` (or your own). `orders`: `order_id, submitted_at, customer, email, phone, delivery_date, item_count, total_qty, status, flags, pdf_link, note, items_hash`. `order_lines`: `order_id, line_no, item_type, size, color, material, finish, packaging, qty, customer, delivery_date, submitted_at`.
2. Create a Google Docs template from `templates/production_order.md` (a header and a table with 5 rows and the markers `{{order_id}}`, `{{customer}}`, `{{delivery_date}}`, `{{note}}` and, per row n from 1 to 5, `{{l<n>_a1}}` to `{{l<n>_a6}}` and `{{l<n>_qty}}`), and a Drive folder for the PDFs.
3. In n8n: Workflows, Import from file, `workflow/k012-order-form.json`.
4. Connect the credentials (below). Replace the placeholders: `YOUR_SHEET_ID` in the two Google Sheets nodes (`Read lookups`, `Read recent orders`) **and in the URL of the four HTTP Request nodes** `Save order`, `Save review row`, `Save error row` and `Save lines`; `YOUR_TEMPLATE_DOC_ID` in `Copy template`; `YOUR_FOLDER_ID` in `Copy template` and `Upload PDF`.
5. Set the workflow timezone to `Europe/Zagreb` (Settings).
6. Execute the workflow, open the form test URL, fill page 1, then page 2. Synthetic examples with the field names: `data/orders/*.json`.

## Credentials (no values in this repository)

- Google Sheets OAuth2 (the two Sheets nodes, and the four HTTP Request nodes that write rows use it as a predefined credential), Google Drive OAuth2 (copy, download, upload), Google Docs OAuth2 (the `Fill template` HTTP Request node uses it as a predefined credential). The only URLs in the export are `docs.googleapis.com` and `sheets.googleapis.com`. The OAuth credentials may need a reconnect if the Google consent screen is in testing mode.

## Cost to run

No language model. Google Sheets, Docs and Drive API calls are free within their quotas. n8n has its own costs.

## Files

- `workflow/k012-order-form.json`: the export (placeholders for credentials and ids); `workflow/build_export.py` rebuilds it from `code/`.
- `code/`: Code node sources (`build_item_fields.js`, `validate_order.js`, `check_duplicate.js`, `build_template_data.js`, `expand_lines.js`).
- `data/`: `lookups.csv`, `generate_orders.py`, `orders/` (17 form payloads), `ground_truth.csv`.
- `tests/`: `rules.test.js` (offline, `node tests/rules.test.js`), `compare_results.py`, `test-results.md`.
- `sample-output/`: rows read from the Sheet after Run 1 (`run1.csv`, `run1_lines.csv`) and Run 2 (`run2.csv`, `run2_lines.csv`), sorted by order ID. PDF links are replaced with `PDF_LINK_REMOVED`; the `_lines` files hold the first nine of the twelve columns.
- `templates/production_order.md`: the text of the Docs template.

MIT license, see `LICENSE`.
