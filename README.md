# n8n-builds
Real problems people have in daily computer work, fixed with n8n. Built in public.

## How it works
- One folder per build: workflow.json (importable, no credentials), README.md, synthetic sample data.
- Every build starts from a real source (a person's question or a job post), described anonymously.
- Each build README: Problem · Source type · Solution · Limits · How to import · Cost to run.
- Time cap: 6 hours per build. What isn't finished goes under "Next".

## Builds
- [k001-order-to-invoice](k001-order-to-invoice): a sales order row in a Google Sheet becomes a draft invoice and packing list as PDFs; a person approves with one status cell.
- [k003-wismo-chatbot](k003-wismo-chatbot): an order-status chatbot. An LLM handles the language, code handles the facts. Needs an OpenRouter key.
- [k018-woocommerce-csv](k018-woocommerce-csv): a supplier product CSV is validated, mapped to the WooCommerce import schema and returned as a ZIP with a report. No LLM.
- [k011-sheet-alerts](k011-sheet-alerts): a Google Sheet that warns you by itself: one email per run listing newly overdue invoices and low stock. No LLM.
- [k002-supplier-drafts](k002-supplier-drafts): Sheet rows become Gmail drafts for suppliers. It never sends. No LLM.
- [k020-invoice-intake](k020-invoice-intake): invoice PDFs from Gmail are read with fixed rules, saved to Drive and listed in a Sheet; duplicates and doubtful ones are flagged. No LLM.
- [k030-lead-intake](k030-lead-intake): a website contact form is saved, scored and answered with a Gmail draft. An LLM only extracts fields, fixed rules score, a person sends. Needs an OpenRouter key.
- [k015-airtable-cleanup](k015-airtable-cleanup): Airtable records older than 14 days are copied to a Google Sheet and deleted only once they are confirmed there. Dry run by default. No LLM.
- [k033-shipping-docs](k033-shipping-docs): shipping documents (BOL, AWB, POD) as PDFs are read by an LLM that only extracts fields; fixed rules check check digits, links between documents and duplicates, and write the result to a Sheet. Needs an OpenRouter key.
- [k012-order-form](k012-order-form): an online order form instead of a paper one. Drop-down lists come from a Google Sheet, fixed rules check the order, and only a valid one gets a PDF production order. No LLM.
- [k034-carrier-audit](k034-carrier-audit): a carrier invoice is compared with the shipments that were sent, charges are added up per shipment, and only the ones that agree are ready to bill; the rest goes to a review tab with the reason. No LLM.

## Notes
- All demo data is synthetic. No customer data, no credentials.
- Follow along: linkedin.com/in/dsadek-builds · X @dsadek_builds
