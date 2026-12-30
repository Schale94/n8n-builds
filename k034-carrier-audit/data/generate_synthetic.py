"""Synthetic shipments and carrier invoices for K034. No real companies, numbers or prices.

The invoice layout follows column positions described in a secondary source (see README).
Charge codes and descriptions are made up for the demo.
"""
import csv
from pathlib import Path

HERE = Path(__file__).parent
WIDTH = 270
CLIENTS = ["Client A (SAMPLE)", "Client B (SAMPLE)", "Client C (SAMPLE)"]
HEAD = ["shipment_id", "tracking_number", "client", "ship_date", "expected_cost"]
FRT, FSC, RES, ADC, FEE = ("FRT", "003", "Ground"), ("FSC", "FSC", "Fuel Surcharge"), ("ACC", "RES", "Residential Surcharge"), ("ACC", "ADC", "Address Correction"), ("MSC", "SVC", "Service Fee")


def trk(n):
    return f"1ZSAMPLE{n:010d}"


def write(name, rows):
    with open(HERE / name, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(rows)


def invoice(name, number, date, charges, total):
    rows = []
    for c in charges:
        r = [""] * WIDTH
        cls, code, desc = c["kind"]
        for col, v in {1: "2.1", 5: date, 6: number, 11: total, 14: c.get("lead", ""), 21: c["t"], 35: c.get("cat", "SHP"), 44: cls, 45: code, 46: desc, 53: c["amount"]}.items():
            r[col - 1] = v
        rows.append(r)
    write(name, rows)


ships, charges, truth = [], [], []


def ship(n, expected="10.00", client=None):
    ships.append([f"S-{len(ships) + 1:03d}", trk(n), client or CLIENTS[n % 3], "2026-12-14", expected])


def charge(t, amount, kind=FRT, **kw):
    charges.append({"t": trk(t) if isinstance(t, int) else t, "amount": amount, "kind": kind, **kw})


def expect(inv, case, key, status, flags=""):
    truth.append([inv, case, trk(key) if isinstance(key, int) else key, status, flags])


for n in range(1, 28):  # clean
    ship(n)
    if n <= 8:
        charge(n, "8.50"); charge(n, "1.50", FSC)
    elif n == 9:
        charge(n, "10.50")
    elif n == 10:
        charge(n, "9.50")
    elif n == 11:  # two packages, same price, one lead number
        charge(n, "5.00", lead=trk(n)); charge(911, "5.00", lead=trk(n))
    else:
        charge(n, "10.00")
    expect("A", "clean", n, "ok")

ship(101); charge(101, "10.51"); expect("A", "t01", 101, "needs_review", "cost_difference")
ship(102); charge(102, "5.00"); expect("A", "t02", 102, "needs_review", "cost_difference")
ship(103); charge(103, "6.00"); charge(103, "4.00", RES); expect("A", "t03", 103, "needs_review", "surcharge")
ship(104); charge(104, "10.00"); charge(104, "4.00", RES); expect("A", "t04", 104, "needs_review", "cost_difference;surcharge")
ship(105); charge(105, "10.00"); charge(105, "10.00"); expect("A", "t05", 105, "needs_review", "cost_difference;duplicate_charge")
charge(106, "10.00"); expect("A", "t06", 106, "needs_review", "not_in_shipments")
charge("", "3.00", FEE, cat="MIS"); expect("A", "t07", "", "needs_review", "missing_tracking")
ship(108); charge(108, "10.00"); expect("A", "clean", 108, "ok")  # unreadable in invoice_e
ship(109); charge(109, "14.10"); charge(109, "-     4.10"); expect("A", "t09", 109, "needs_review", "credit")
ship(110); ship(110); charge(110, "10.00"); expect("A", "t10", 110, "needs_review", "duplicate_shipment")
ship(111, ""); charge(111, "10.00"); expect("A", "t11", 111, "needs_review", "missing_expected_cost")
ship(112); expect("A", "t12", 112, "not_billed")
ship(113, client="=1+1"); charge(113, "10.00"); expect("A", "t13", 113, "ok")
ship(114); charge("7.94E+11", "10.00"); expect("A", "t14", "7.94E+11", "needs_review", "invalid_tracking"); expect("A", "t14", 114, "not_billed")
ship(115); charge(115, "9.80"); charge(115, "0.20", cat="ADJ"); expect("A", "t15", 115, "needs_review", "correction")


def total(cs):
    return f"{sum(round(float(c['amount'].replace(' ', '')) * 100) for c in cs) / 100:.2f}"


write("shipments_a.csv", [HEAD] + ships)
invoice("invoice_a.csv", "0000034001", "2026-12-19", charges, total(charges))
# the same invoice with one amount that cannot be read: refused, then invoice_a.csv is the corrected file
broken = [{**c, "amount": "abc"} if c["t"] == trk(108) else c for c in charges]
invoice("invoice_e_unreadable_amount.csv", "0000034001", "2026-12-19", broken, total(charges))

ships, charges = [], []
for n in (201, 202, 203):
    ship(n); charge(n, "10.00"); expect("B", "clean", n, "ok")
ship(112); charge(112, "10.00"); expect("B", "late", 112, "ok")
ship(13); charge(13, "10.00"); expect("B", "repeat", 13, "needs_review", "duplicate_charge;previously_billed")
ship(12); charge(12, "6.00", ADC); expect("B", "late_fee", 12, "needs_review", "previously_billed;surcharge")
write("shipments_b.csv", [HEAD] + ships)
invoice("invoice_b.csv", "0000034002", "2026-12-26", charges, total(charges))

clean = charges[:3]
invoice("invoice_c_wrong_total.csv", "0000034003", "2026-12-26", clean, "31.00")
with open(HERE / "invoice_c_wrong_total.csv", newline="", encoding="utf-8") as f:
    write("invoice_d_250_columns.csv", [r[:250] for r in csv.reader(f)])
write("ground_truth.csv", [["invoice", "case", "tracking_number", "status", "flags"]] + truth)
