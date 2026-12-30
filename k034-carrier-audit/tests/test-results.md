# Test results, 28 and 30 Dec 2026

Synthetic data only. The "test copy" is a second workflow with the same processing nodes, where a Code node makes the files instead of an upload and Set nodes replace the two final pages. It is not part of this package.

## Current version, 30 Dec 2026

The code in both workflows was compared with `code/reconcile.js` and is the same. The runs started with an empty Sheet.

| Test | Where | Result |
|---|---|---|
| All cases of A and B, repeated invoice, wrong total, 250 columns, swapped, empty files, two invoices, formula text, unreadable amount, missing row, tab ids not set, blank row, letter case | offline | 21 of 21 checks passed; A: 29 ready, 12 review, 2 not on this invoice, 412.51 of 412.51 |
| Invoice E, one unreadable amount | test copy, run 692 | refused, the message names row 47 |
| Charges do not add up to the total | test copy, run 693 | refused |
| Files swapped | test copy, run 694 | refused; after runs 692 to 694 `charges` and `runs` still had only their headers |
| Invoice E uploaded through the form | main workflow, run 695 | refused, the problem page in the browser names row 47 |
| Invoice file uploaded in both fields (a real mistake during the test) | main workflow, run 696 | refused, the problem page asks if the files are swapped |
| Invoice A uploaded through the form | main workflow, run 697 | 29 ready, 12 review, 2 not on this invoice; 412.51 of 412.51; result page shown |
| Invoice B uploaded through the form after A | main workflow, run 698 | 4 ready, 2 review; 56.00 of 56.00; result page shown |
| Invoice A again | test copy, run 699 | refused as already processed, no new row in `runs` |
| 250 columns | test copy, run 700 | refused, no new row in `runs` |

After runs 697 and 698 all rows of the four tabs (14, 33, 61 and 2) were equal to the offline result.

## Earlier version, 28 Dec 2026

These runs used an invoice A that still had one unreadable amount. The failed write, the unreadable history and the unreadable file were not repeated on the current version; the nodes they test did not change.

| Test | Where | Result |
|---|---|---|
| Invoice A | test copy, run 682 | 28 ready, 13 review, 2 not billed; 280.00 + 122.51 = 402.51 read of 412.51; client `=1+1` stayed text; leading zeros kept |
| Invoice A again | test copy, run 683 | refused, 0 new rows |
| Invoice B | test copy, run 686 | 4 ready, 2 review; 56.00 of 56.00 |
| Charges do not add up to the total | test copy, run 679 | refused, nothing written |
| 250 columns | test copy, run 680 | refused, nothing written |
| Files swapped | test copy, run 681 | refused, nothing written |
| Last part of the write invalid | test copy, run 684 | Google refused the request, no row of B in any tab |
| History cannot be read | test copy, run 685 | stopped before the write |
| Invoice file cannot be read | test copy, run 689 | refused, nothing written |
| Form sent without files | main workflow, run 688 | reaches the problem page, once |
| Invoice A uploaded through the form in a browser, empty Sheet | main workflow, run 690 | 28 ready, 13 review, 2 not billed; 402.51 of 412.51; result page shown |
| Invoice B uploaded through the form after A | main workflow, run 691 | 4 ready, 2 review; 56.00 of 56.00; result page shown |

Found and fixed:

- Two packages of one shipment with the same price were flagged as a repeated charge. The rule now uses the package number.
- `difference` showed -10 for a shipment with an unreadable amount. It is now empty. Run 682 was made before this fix; run 690 was made after it and shows the empty value.
- When a file could not be read, the run continued on two paths at once (run 687). It now follows one path. Runs 679 to 686 were made before this change; it only affects files that cannot be read.

Changed after a review on 28 Dec 2026, tested in n8n on 30 Dec 2026 as listed above:

- The run stops when the four tab ids are not set or not different. Before, a forgotten id could send the charge history to another tab, and a repeated invoice would pass.
- **One unreadable amount now refuses the whole invoice** and the page names the row. Before, the check against the invoice total was skipped for the whole invoice, the other shipments still became ready to bill, and a corrected file was refused as already processed. The flag `invalid_amount` and the column `unreadable_amounts` are gone. The case moved from invoice A to `data/invoice_e_unreadable_amount.csv`, which is invoice A with one broken amount.
- A shipment number used twice shows both shipment ids. Blank rows in the shipments file are ignored. Categories are read in any letter case.
- The result page says "not on this invoice" instead of "not billed yet".

Not tested: a real carrier invoice, a phone or another browser, two uploads at the same moment, import into another n8n instance.

Import, 30 Dec 2026: the export was imported from the file as a new workflow in the same n8n instance. Nodes, connections and code are the same as in the file; n8n leaves out some default values. Run 701, form in test mode, no credential and no Sheet set: both files were read, then the run stopped at `Read charge history` ("Credentials not found") and showed the problem page. Nothing was written.
