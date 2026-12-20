"""Compare a run export (sample-output/runN.csv, read from the Sheet) with data/sample-docs/ground_truth.csv.
Usage: python tests/compare_results.py sample-output/run1.csv
Field accuracy counts only fields that are filled in the ground truth. exp_flags must be a subset of the flags found."""
import csv, os, sys
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
gt = {r["file_name"]: r for r in csv.DictReader(open(os.path.join(root, "data", "sample-docs", "ground_truth.csv"), encoding="utf-8"))}
run = {r["file_name"]: r for r in csv.DictReader(open(sys.argv[1], encoding="utf-8"))}
FIELDS = ["doc_number", "reference_number", "shipper", "consignee", "origin", "destination", "pieces", "gross_weight_kg", "issue_date"]
ok_f = tot_f = 0
wrong = []
matrix = {}
false_ok = []
status_bad = []
for f, g in gt.items():
    r = run.get(f)
    if r is None:
        status_bad.append((f, "missing row")); continue
    matrix[(g["exp_status"], r["status"])] = matrix.get((g["exp_status"], r["status"]), 0) + 1
    if r["status"] == "ok" and g["exp_status"] != "ok": false_ok.append(f)
    if r["status"] != g["exp_status"]: status_bad.append((f, r["status"] + " expected " + g["exp_status"]))
    elif g["exp_flags"] and not set(g["exp_flags"].split(";")) <= set(r["flags"].split(", ")): status_bad.append((f, "flags " + r["flags"] + " expected " + g["exp_flags"]))
    if g["doc_type"] in ("bol", "awb", "pod"):
        for k in FIELDS:
            if g[k] != "":
                tot_f += 1
                if str(r[k]) == str(g[k]): ok_f += 1
                else: wrong.append((f, k, g[k], r[k], r["status"]))
print(f"rows {len(run)} of {len(gt)} files")
print(f"field accuracy {ok_f}/{tot_f} = {100.0 * ok_f / tot_f:.1f}%")
for w in wrong: print("  wrong field:", w)
print("status matrix (expected, got): count")
for k, v in sorted(matrix.items()): print("  ", k, v)
print("false ok (expected not ok, got ok):", false_ok or "none")
print("status or flag mismatches:", status_bad or "none")
print("silent errors (wrong field on an ok row):", [w for w in wrong if w[4] == "ok"] or "none")
