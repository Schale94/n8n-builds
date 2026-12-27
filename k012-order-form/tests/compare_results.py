"""Compare Sheet rows with data/ground_truth.csv and data/orders/*.json (no extra packages).

Usage:
  python tests/compare_results.py sample-output/run1.csv --lines sample-output/run1_lines.csv
  python tests/compare_results.py sample-output/run2.csv --lines sample-output/run2_lines.csv --run2

run*.csv holds rows of the `orders` tab (header order_id,...), run*_lines.csv rows of the `order_lines` tab.
With --lines, every order must have exactly the item rows the customer sent, whatever its status.
--since <ISO time> skips rows submitted earlier, for a file that also holds other test rows.
Customers are matched by "SAMPLE Case N Trading"; case 16 has two rows (first = t10a, second = t10b).
"""
import csv
import json
import re
import sys

HERE = __file__.rsplit("tests", 1)[0].rstrip("/\\") or "."


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


ATTRS = ["item_type", "size", "color", "material", "finish", "packaging"]


def sent_items(case_id):
    """The items in the payload, as (line_no, six attributes, qty); an item is skipped only if it is all empty."""
    with open(f"{HERE}/data/orders/{case_id}.json", encoding="utf-8") as f:
        form = json.load(f)
    items = []
    for n in range(1, 6):
        values = [str(form[f"Item {n} {a}"]) for a in ATTRS] + [str(form[f"Item {n} qty"])]
        if any(values):
            items.append((str(n), *values))
    return items


def main(argv):
    run2 = "--run2" in argv
    since = argv[argv.index("--since") + 1] if "--since" in argv else ""
    lines_path = argv[argv.index("--lines") + 1] if "--lines" in argv else None
    rows = [r for r in read(argv[1]) if r["submitted_at"] >= since]
    lines = read(lines_path) if lines_path else None
    truth = read(HERE + "/data/ground_truth.csv")
    case_no = {}
    n = 0
    for t in truth:
        n += 1
        case_no[t["case_id"]] = n if t["case_id"] != "t10b_duplicate_second" else 16
    by_cust = {}
    for r in sorted(rows, key=lambda r: r["submitted_at"]):
        m = re.match(r"SAMPLE Case (\d+) Trading", r["customer"])
        if m:
            by_cust.setdefault(int(m.group(1)), []).append(r)
    ok = bad = 0
    pdfs_for_invalid = 0
    new_ok = 0
    for t in truth:
        no = case_no[t["case_id"]]
        cand = by_cust.get(no, [])
        idx = 1 if t["case_id"] == "t10b_duplicate_second" else 0
        if idx >= len(cand):
            print(f"MISSING {t['case_id']}")
            bad += 1
            continue
        r = cand[idx]
        exp_status = t["expected_status"]
        exp_flags = [f for f in t["expected_flags"].split(";") if f]
        exp_pdf = t["expects_pdf"] == "true"
        if run2 and t["item_count"] != "0":
            exp_flags = sorted(set(exp_flags + ["possible_duplicate"]))
            exp_status, exp_pdf = "needs_review", False
        checks = {
            "status": r["status"] == exp_status,
            "flags": r["flags"] == ";".join(sorted(exp_flags)),
            "item_count": r["item_count"] == t["item_count"],
            "total_qty": r["total_qty"] == t["total_qty"],
            "pdf": bool(r["pdf_link"]) == exp_pdf,
        }
        if lines is not None:
            got = sorted((l["line_no"], *[l[a] for a in ATTRS], l["qty"]) for l in lines if l["order_id"] == r["order_id"])
            checks["item rows"] = got == sorted(sent_items(t["case_id"]))
        if r["status"] != "ok" and r["pdf_link"]:
            pdfs_for_invalid += 1
        if r["status"] == "ok":
            new_ok += 1
        if all(checks.values()):
            ok += 1
        else:
            bad += 1
            print(f"FAIL {t['case_id']}: " + ", ".join(k for k, v in checks.items() if not v) + f" | got {r['status']} {r['flags']}")
    print(f"cases {ok + bad}: correct {ok}, wrong {bad}; PDFs for non-ok rows {pdfs_for_invalid}; ok rows {new_ok}")
    return 0 if bad == 0 and pdfs_for_invalid == 0 else 1


sys.exit(main(sys.argv))
