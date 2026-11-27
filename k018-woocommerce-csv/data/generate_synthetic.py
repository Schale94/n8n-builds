#!/usr/bin/env python3
"""K018: synthetic supplier CSV (7,400 rows), ground truth and a WooCommerce probe CSV.

Standard library only, no network, deterministic (seed 18).
All data is made up (SKUs look like SYN-000001). Run:
    python generate_synthetic.py
Output in the same folder: supplier_catalog_synthetic.csv, ground_truth.csv, probe_wc_10.csv
"""
import csv
import random
from pathlib import Path

SEED = 18
N_ROWS = 7400
OUT = Path(__file__).resolve().parent

# injected errors per rule: (rule, expected action, count)
DEFECTS = [
    ("R01_duplicate_sku", "reject", 60),
    ("R02_empty_name", "reject", 40),
    ("R03_invalid_price", "reject", 50),
    ("R04_hs_missing", "flag", 80),
    ("R05_hs_invalid", "flag", 70),
    ("R06_origin_invalid", "flag", 40),
    ("R07_invalid_qty", "flag", 30),
    ("R08_category_missing", "flag", 30),
]

NOUNS = ["Bolt", "Nut", "Washer", "Bracket", "Hinge", "Valve", "Gasket", "Clamp",
         "Bearing", "Spring", "Fitting", "Hook", "Pin", "Rivet", "Coupling", "Plug"]
MATERIALS = ["Steel", "Brass", "Aluminium", "Nylon", "Copper", "Zinc", "Rubber", "Bronze"]
SIZES = ["M4", "M6", "M8", "M10", "M12", "1/4in", "3/8in", "1/2in", "20mm", "32mm"]
CATEGORY_BY_NOUN = {
    "Bolt": "Fasteners > Bolts", "Nut": "Fasteners > Nuts",
    "Washer": "Fasteners > Washers", "Pin": "Fasteners > Pins",
    "Rivet": "Fasteners > Rivets", "Bracket": "Hardware > Brackets",
    "Hinge": "Hardware > Hinges", "Clamp": "Hardware > Clamps",
    "Hook": "Hardware > Hooks", "Valve": "Plumbing > Valves",
    "Fitting": "Plumbing > Fittings", "Coupling": "Plumbing > Couplings",
    "Plug": "Plumbing > Plugs", "Bearing": "Industrial > Bearings",
    "Spring": "Industrial > Springs", "Gasket": "Sealing > Gaskets",
}
HS_CODES = ["731815", "731816", "731822", "830210", "830242", "848180", "848210",
            "732010", "401693", "732690", "73181500", "83021000"]
ORIGINS = ["DE", "IT", "PL", "CN", "TR", "ES", "HR", "CZ", "TW", "SI"]

HEADER = ["item_no", "title", "category", "price", "qty", "weight_kg",
          "hs_code", "origin", "description"]


def clean_row(i, rng):
    noun = rng.choice(NOUNS)
    title = f"{rng.choice(MATERIALS)} {noun} {rng.choice(SIZES)}"
    return {
        "item_no": f"SYN-{i + 1:06d}",
        "title": title,
        "category": CATEGORY_BY_NOUN[noun],
        "price": f"{rng.uniform(0.2, 180):.2f}",
        "qty": str(rng.randint(0, 5000)),
        "weight_kg": f"{rng.uniform(0.01, 12):.2f}",
        "hs_code": rng.choice(HS_CODES),
        "origin": rng.choice(ORIGINS),
        "description": f"Synthetic test item: {title}.",
    }


def main():
    rng = random.Random(SEED)
    rows = [clean_row(i, rng) for i in range(N_ROWS)]

    total = sum(d[2] for d in DEFECTS)
    # the first 100 rows never get an error (they are the sources of duplicates)
    idx = rng.sample(range(100, N_ROWS), total)
    sources = rng.sample(range(0, 100), DEFECTS[0][2])
    truth = []
    pos = 0
    for rule, action, count in DEFECTS:
        chosen = idx[pos:pos + count]
        pos += count
        for k, r in enumerate(chosen):
            row = rows[r]
            if rule == "R01_duplicate_sku":
                row["item_no"] = rows[sources[k]]["item_no"]
            elif rule == "R02_empty_name":
                row["title"] = rng.choice(["", "   "])
            elif rule == "R03_invalid_price":
                row["price"] = rng.choice(["N/A", "-5.00", "0", "12,50 EUR", ""])
            elif rule == "R04_hs_missing":
                row["hs_code"] = ""
            elif rule == "R05_hs_invalid":
                row["hs_code"] = rng.choice(["73181", "ABC123", "7318.15", "123456789012345"])
            elif rule == "R06_origin_invalid":
                row["origin"] = rng.choice(["", "GER", "D", "12"])
            elif rule == "R07_invalid_qty":
                row["qty"] = str(-rng.randint(1, 50))
            elif rule == "R08_category_missing":
                row["category"] = ""
            truth.append({"row": r + 1, "item_no": row["item_no"],
                          "rule": rule, "expected_action": action})

    truth.sort(key=lambda t: t["row"])

    with open(OUT / "supplier_catalog_synthetic.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=HEADER)
        w.writeheader()
        w.writerows(rows)

    with open(OUT / "ground_truth.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["row", "item_no", "rule", "expected_action"])
        w.writeheader()
        w.writerows(truth)

    write_probe()

    print(f"Rows: {N_ROWS}; injected errors: {len(truth)}")
    for rule, action, count in DEFECTS:
        print(f"  {rule}: {count} ({action})")


def write_probe():
    """10 rows in the WooCommerce schema for a trial import: duplicate-SKU behaviour
    inside one file, customs columns (WooCommerce 11.3.1), draft rows with a meta note."""
    cols = ["Type", "SKU", "Name", "Published", "Regular price", "In stock?", "Stock",
            "Weight (kg)", "Categories", "Description",
            "Commodity code (HS code)", "Country of origin", "meta:k018_review"]
    base = [
        ["simple", "PROBE-001", "Steel Bolt M8", "1", "1.20", "1", "100", "0.05",
         "Fasteners > Bolts", "Probe item 1", "731815", "DE", ""],
        ["simple", "PROBE-002", "Brass Nut M8", "1", "0.80", "1", "250", "0.02",
         "Fasteners > Nuts", "Probe item 2", "731816", "IT", ""],
        ["simple", "PROBE-003", "Zinc Washer M8", "1", "0.10", "1", "900", "0.01",
         "Fasteners > Washers", "Probe item 3", "731822", "PL", ""],
        ["simple", "PROBE-004", "Copper Hinge 32mm", "1", "4.50", "1", "40", "0.30",
         "Hardware > Hinges", "Probe item 4", "830210", "CN", ""],
        ["simple", "PROBE-005", "Steel Bracket 20mm", "1", "2.35", "1", "75", "0.20",
         "Hardware > Brackets", "Probe item 5", "830242", "TR", ""],
        # HS code missing: draft with a note
        ["simple", "PROBE-006", "Nylon Valve 1/2in", "-1", "9.90", "1", "15", "0.40",
         "Plumbing > Valves", "Probe item 6 (HS missing)", "", "ES", "hs_missing"],
        # duplicate SKU inside the same file (same SKU as PROBE-002, different name)
        ["simple", "PROBE-002", "Brass Nut M8 DUPLICATE", "1", "0.95", "1", "10", "0.02",
         "Fasteners > Nuts", "Probe item 7 (duplicate of 002)", "731816", "IT", ""],
        # invalid country: draft with a note
        ["simple", "PROBE-008", "Rubber Gasket 32mm", "-1", "0.65", "1", "300", "0.03",
         "Sealing > Gaskets", "Probe item 8 (origin invalid)", "401693", "GER", "origin_invalid"],
        ["simple", "PROBE-009", "Bronze Bearing 20mm", "1", "14.00", "1", "20", "0.90",
         "Industrial > Bearings", "Probe item 9", "848210", "HR", ""],
        ["simple", "PROBE-010", "Aluminium Spring M6", "1", "1.75", "1", "60", "0.04",
         "Industrial > Springs", "Probe item 10", "732010", "CZ", ""],
    ]
    with open(OUT / "probe_wc_10.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        w.writerows(base)


if __name__ == "__main__":
    main()
