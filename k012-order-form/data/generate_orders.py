"""Generate the synthetic K012 test set (no extra Python packages), v0.2.

Writes data/orders/<case_id>.json (form fields as the n8n Form Trigger hands them over)
and data/ground_truth.csv. Items are six attributes from data/lookups.csv plus a quantity.
All customers are fictional (SAMPLE), e-mails @example.com, phones in +1 555 0100..0199.
Run order = order of ground_truth.csv.
"""
import csv
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ATTRS = ["item_type", "size", "color", "material", "finish", "packaging"]
rows = list(csv.DictReader(open(os.path.join(HERE, "lookups.csv"), encoding="utf-8")))
LOOK = {a: [r[a] for r in rows if r[a]] for a in ATTRS}
FUTURE, PAST = "2027-06-15", "2020-01-15"


def line(pick, qty, **override):
    d = {a: LOOK[a][pick % len(LOOK[a])] for a in ATTRS}
    d.update(override)
    d["qty"] = qty
    return d


def form(n, items, delivery=FUTURE, note=""):
    f = {"Company": f"SAMPLE Case {n} Trading", "Email": f"case{n}@example.com",
         "Phone": f"+1 555 01{n:02d}", "Delivery date": delivery, "Note": note}
    for i in range(1, 6):
        it = items[i - 1] if i - 1 < len(items) else None
        for a in ATTRS:
            f[f"Item {i} {a}"] = it[a] if it else ""
        f[f"Item {i} qty"] = it["qty"] if it else ""
    return f


cases = []


def add(case_id, f, status, flags, item_count, total_qty):
    cases.append((case_id, f, status, ";".join(sorted(flags)), item_count, total_qty, status == "ok"))


add("v1_one_item", form(1, [line(0, 24)]), "ok", [], 1, 24)
add("v2_two_items", form(2, [line(0, 10), line(1, 48)], note="Deliver to loading dock B"), "ok", [], 2, 58)
add("v3_three_items", form(3, [line(0, 5), line(1, 12), line(2, 100)]), "ok", [], 3, 117)
add("v4_four_items", form(4, [line(0, 1), line(1, 2), line(2, 3), line(3, 4)]), "ok", [], 4, 10)
add("v5_five_items", form(5, [line(0, 500), line(1, 7), line(2, 8), line(3, 9), line(4, 10)]), "ok", [], 5, 534)
f = form(6, [line(0, 30), line(1, 40)])
for a in ATTRS + ["qty"]:  # move item 2 to slot 3: empty item in the middle
    f[f"Item 3 {a}"] = f[f"Item 2 {a}"]
    f[f"Item 2 {a}"] = ""
add("v6_gap_in_middle", f, "ok", [], 2, 70)

add("t01_no_items", form(7, []), "needs_review", ["no_items"], 0, 0)
bad = line(1, 10)
bad["qty"] = ""
bad["finish"] = ""
add("t02_partial_item", form(8, [line(1, 6), bad]), "needs_review", ["partial_item@L2"], 2, 6)
add("t03_qty_zero", form(9, [line(0, 0)]), "needs_review", ["qty_invalid@L1"], 1, 0)
add("t04_qty_negative", form(10, [line(0, 4), line(2, -3)]), "needs_review", ["qty_invalid@L2"], 2, 4)
add("t05_qty_decimal", form(11, [line(1, 2.5)]), "needs_review", ["qty_invalid@L1"], 1, 0)
add("t06_qty_over_limit", form(12, [line(3, 501)]), "needs_review", ["qty_over_limit@L1"], 1, 0)
add("t07_value_not_in_lookups", form(13, [line(1, 12, color="magenta")]), "needs_review", ["value_not_in_lookups@L1"], 1, 12)
add("t08_date_in_past", form(14, [line(2, 20)], delivery=PAST), "needs_review", ["delivery_date_past"], 1, 20)
add("t09_note_formula", form(15, [line(0, 9)], note="=SUM(1,1)"), "needs_review", ["formula_like_text"], 1, 9)
dup = form(16, [line(2, 15), line(3, 25)])
add("t10a_duplicate_first", dup, "ok", [], 2, 40)
add("t10b_duplicate_second", dict(dup), "needs_review", ["possible_duplicate"], 2, 40)

os.makedirs(os.path.join(HERE, "orders"), exist_ok=True)
with open(os.path.join(HERE, "ground_truth.csv"), "w", newline="", encoding="utf-8") as gt:
    w = csv.writer(gt)
    w.writerow(["case_id", "expected_status", "expected_flags", "item_count", "total_qty", "expects_pdf"])
    for case_id, f, status, flags, ic, tq, pdf in cases:
        with open(os.path.join(HERE, "orders", case_id + ".json"), "w", encoding="utf-8") as fh:
            json.dump(f, fh, indent=2)
        w.writerow([case_id, status, flags, ic, tq, str(pdf).lower()])
print(f"{len(cases)} cases written")
