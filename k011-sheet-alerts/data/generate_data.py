#!/usr/bin/env python3
"""K011 synthetic data generator (stdlib only, fixed seed).

Writes invoices.csv, stock.csv and ground_truth.json next to this script (or to
the folder given as first argument). Dates are relative to the generation day,
so run it on the day you test. All data is synthetic.

Rules (ground truth):
  invoice alert: status == "open" and due_date (ISO YYYY-MM-DD) < today
  stock alert:   qty < min_qty (both non-negative integers)
  invalid row:   never alerts, must go to the log tab with a reason
                 (invoice: due_date not ISO, or status not open/paid; stock: qty or min_qty not a non-negative integer;
                 the invoice amount is not validated)
"""
import csv
import json
import random
import sys
from datetime import date, timedelta
from pathlib import Path

SEED = 11
out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
out.mkdir(parents=True, exist_ok=True)
rnd = random.Random(SEED)
today = date.today()
iso = lambda d: d.isoformat()

SUPPLIERS = [f"Demo Supplier {i:02d}" for i in range(1, 21)]
ITEMS = [f"Demo Item {i:03d}" for i in range(1, 101)]

# ---------- invoices (200) ----------
inv = []  # (kind, due_date, status, amount)
for _ in range(40):
    inv.append(("overdue", iso(today - timedelta(days=rnd.randint(1, 60))), "open", f"{rnd.uniform(50, 5000):.2f}"))
for _ in range(10):
    inv.append(("due_today", iso(today), "open", f"{rnd.uniform(50, 5000):.2f}"))
for _ in range(60):
    inv.append(("future", iso(today + timedelta(days=rnd.randint(1, 60))), "open", f"{rnd.uniform(50, 5000):.2f}"))
for _ in range(70):
    inv.append(("paid", iso(today + timedelta(days=rnd.randint(-90, 30))), "paid", f"{rnd.uniform(50, 5000):.2f}"))
BAD_INV = [
    ("blank_date", "", "open", "120.00"),
    ("text_date", "next friday", "open", "120.00"),
    ("wrong_format_date", "05/03/2026", "open", "120.00"),
    ("text_amount", iso(today - timedelta(days=5)), "open", "abc"),
    ("unknown_status", iso(today - timedelta(days=5)), "pending", "120.00"),
]
for i in range(20):
    name = BAD_INV[i % 5][0]
    # amount is only displayed in the email, never validated: a garbage amount on an overdue open invoice still alerts
    kind = "overdue_bad_amount" if name == "text_amount" else "invalid:" + name
    inv.append((kind,) + BAD_INV[i % 5][1:])
rnd.shuffle(inv)

invoices_rows, gt_inv_alert, gt_inv_invalid = [], [], {}
for n, (kind, due, status, amount) in enumerate(inv, start=1):
    iid = f"INV-{n:04d}"
    invoices_rows.append([iid, rnd.choice(SUPPLIERS), amount, due, status, "", ""])
    if kind in ("overdue", "overdue_bad_amount"):
        gt_inv_alert.append(iid)
    elif kind.startswith("invalid:"):
        gt_inv_invalid[iid] = kind.split(":", 1)[1]

with open(out / "invoices.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["invoice_id", "supplier", "amount", "due_date", "status", "alert_state", "alerted_at"])
    w.writerows(invoices_rows)

# ---------- stock (100) ----------
stk = []  # (kind, qty, min_qty)
for _ in range(25):
    m = rnd.randint(5, 50)
    stk.append(("low", str(rnd.randint(0, m - 1)), str(m)))
for _ in range(10):
    m = rnd.randint(5, 50)
    stk.append(("at_min", str(m), str(m)))
for _ in range(55):
    m = rnd.randint(5, 50)
    stk.append(("ok", str(m + rnd.randint(1, 100)), str(m)))
BAD_STK = [
    ("text_qty", "many", "10"),
    ("blank_min", "5", ""),
    ("negative_qty", "-3", "10"),
    ("text_min", "5", "ten"),
    ("blank_qty", "", "10"),
]
for i in range(10):
    stk.append(("invalid:" + BAD_STK[i % 5][0],) + BAD_STK[i % 5][1:])
rnd.shuffle(stk)

stock_rows, gt_stk_alert, gt_stk_invalid = [], [], {}
items = rnd.sample(ITEMS, 100)
for n, (kind, qty, mn) in enumerate(stk, start=1):
    sku = f"SKU-{n:04d}"
    stock_rows.append([sku, items[n - 1], qty, mn, "", ""])
    if kind == "low":
        gt_stk_alert.append(sku)
    elif kind.startswith("invalid:"):
        gt_stk_invalid[sku] = kind.split(":", 1)[1]

with open(out / "stock.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["sku", "item", "qty", "min_qty", "alert_state", "alerted_at"])
    w.writerows(stock_rows)

truth = {
    "seed": SEED,
    "generated_on": iso(today),
    "note": "Synthetic data. Dates are relative to generated_on; test on the same day.",
    "invoices": {
        "total": len(invoices_rows),
        "expected_alerts": sorted(gt_inv_alert),
        "expected_invalid": gt_inv_invalid,
    },
    "stock": {
        "total": len(stock_rows),
        "expected_alerts": sorted(gt_stk_alert),
        "expected_invalid": gt_stk_invalid,
    },
    "expected_first_run": {
        "emails": 1,
        "invoice_rows": len(gt_inv_alert),
        "stock_rows": len(gt_stk_alert),
        "log_rows": len(gt_inv_invalid) + len(gt_stk_invalid),
    },
}
with open(out / "ground_truth.json", "w", encoding="utf-8") as f:
    json.dump(truth, f, indent=2, ensure_ascii=False)

print(f"OK {iso(today)}: invoices={len(invoices_rows)} (alerts {len(gt_inv_alert)}, invalid {len(gt_inv_invalid)}), "
      f"stock={len(stock_rows)} (alerts {len(gt_stk_alert)}, invalid {len(gt_stk_invalid)})")
