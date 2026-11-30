import random, subprocess, csv, os, sys
from decimal import Decimal, ROUND_HALF_UP

S = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(S, "k020_set")
os.makedirs(OUT, exist_ok=True)
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
random.seed(20)

def q(x): return Decimal(x).quantize(Decimal("0.01"), ROUND_HALF_UP)
def hr(x):
    s = f"{q(x):,.2f}"; return s.replace(",", "X").replace(".", ",").replace("X", ".")
def en(x): return f"{q(x):,.2f}"

ITEMS = [("Cement CEM II 25 kg", 6.5), ("Pijesak 0-4 mm (t)", 28), ("Daska 24x100 mm (m3)", 310), ("Kabel NYM 3x1,5 (m)", 1.2),
         ("Staklo 4 mm (m2)", 45), ("Boja fasadna 15 l", 62), ("Lim za plocice 25 kg", 11.5), ("Cijev PVC 110 mm (m)", 7.8),
         ("Crijep (kom)", 1.9), ("Armaturna mreza (kom)", 38)]
PROJ = ["Vila Zeleni Brijeg", "Kuca More 3", "Vila Hrast", "Apartman Sunce", "Kuca Dolac"]

def make(i, supplier, layout, date, number, extra_total=0):
    n = random.randint(2, 4)
    rows = []
    net = Decimal(0)
    for name, p in random.sample(ITEMS, n):
        qty = random.randint(2, 40)
        amt = q(Decimal(str(p)) * qty)
        rows.append((name, qty, q(Decimal(str(p))), amt)); net += amt
    vat = q(net * Decimal("0.25"))
    total = net + vat + Decimal(str(extra_total))
    return dict(i=i, supplier=supplier, layout=layout, date=date, number=number, rows=rows, net=net, vat=vat, total=total,
                proj=random.choice(PROJ))

CSS = "<style>body{font-family:Arial,sans-serif;font-size:12pt;margin:40px}table{border-collapse:collapse;width:100%}td,th{border:1px solid #888;padding:6px;text-align:left}.r{text-align:right}</style>"

def d_hr(d): return f"{d[8:10]}.{d[5:7]}.{d[0:4]}."

def html(inv):
    L = inv["layout"]; r = inv["rows"]
    if L == "A":
        tr = "".join(f"<tr><td>{a}</td><td>{b}</td><td class='r'>{hr(c)}</td><td class='r'>{hr(d)}</td></tr>" for a, b, c, d in r)
        return f"""<!DOCTYPE html><html lang="hr"><head><meta charset="utf-8"><title>Racun</title>{CSS}</head><body>
<h2>{inv['supplier']}</h2><p>Ulica Primjera 1, 10000 Grad Primjer</p><h3>RAČUN br. {inv['number']}</h3>
<p>Datum izdavanja: {d_hr(inv['date'])}<br>Datum dospijeća: {d_hr('2026-12-20')}<br>Projekt: {inv['proj']}</p>
<table><tr><th>Opis</th><th>Količina</th><th class="r">Cijena</th><th class="r">Iznos</th></tr>{tr}</table>
<p>Osnovica: {hr(inv['net'])} EUR<br>PDV 25 %: {hr(inv['vat'])} EUR<br><b>Ukupno za platiti: {hr(inv['total'])} EUR</b></p>
<p><small>Sintetski podaci, nije stvarni račun.</small></p></body></html>"""
    if L == "B":
        tr = "".join(f"<tr><td>{a}</td><td>{b}</td><td class='r'>{en(c)}</td><td class='r'>{en(d)}</td></tr>" for a, b, c, d in r)
        return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Invoice</title>{CSS}</head><body>
<h2>{inv['supplier']}</h2><p>1 Example Road, Sampletown</p><h3>INVOICE</h3>
<p>Invoice No: {inv['number']}<br>Issue date: {inv['date']}<br>Due date: 2026-12-20<br>Project: {inv['proj']}</p>
<table><tr><th>Description</th><th>Qty</th><th class="r">Unit price</th><th class="r">Amount</th></tr>{tr}</table>
<p>Subtotal: {en(inv['net'])} EUR<br>VAT (25%): {en(inv['vat'])} EUR<br><b>Total due: {en(inv['total'])} EUR</b></p>
<p><small>Synthetic data, not a real invoice.</small></p></body></html>"""
    tr = "".join(f"<tr><td>{a}</td><td>{b}</td><td class='r'>{hr(c)} €</td><td class='r'>{hr(d)} €</td></tr>" for a, b, c, d in r)
    return f"""<!DOCTYPE html><html lang="hr"><head><meta charset="utf-8"><title>Faktura</title>{CSS}</head><body>
<h2>{inv['supplier']}</h2><p>Trg Uzorka 5, 21000 Grad Uzorak</p><h3>Faktura / Invoice</h3>
<p>Broj dokumenta: {inv['number']}<br>Datum: {d_hr(inv['date'])}<br>Rok plaćanja: {d_hr('2026-12-20')}<br>Gradilište: {inv['proj']}</p>
<table><tr><th>Naziv</th><th>Kol.</th><th class="r">Cijena</th><th class="r">Vrijednost</th></tr>{tr}</table><br>
<table style="width:60%;margin-left:40%"><tr><td>Ukupno bez PDV-a</td><td class="r">{hr(inv['net'])} €</td></tr>
<tr><td>PDV 25%</td><td class="r">{hr(inv['vat'])} €</td></tr><tr><td><b>Ukupno s PDV-om</b></td><td class="r"><b>{hr(inv['total'])} €</b></td></tr></table>
<p><small>Sintetski podaci, nije stvarni račun.</small></p></body></html>"""

def render(htmlstr, name):
    h = os.path.join(OUT, name + ".html")
    open(h, "w", encoding="utf-8").write(htmlstr)
    pdf = os.path.join(OUT, name + ".pdf")
    subprocess.run([EDGE, "--headless", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={pdf}", "file:///" + h.replace("\\", "/")],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
    return pdf

def shot(htmlstr, name):
    h = os.path.join(OUT, name + "_src.html")
    open(h, "w", encoding="utf-8").write(htmlstr)
    png = os.path.join(OUT, name + ".png")
    subprocess.run([EDGE, "--headless", "--disable-gpu", f"--screenshot={png}", "--window-size=900,1000", "file:///" + h.replace("\\", "/")],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
    img = f'<!DOCTYPE html><html><body style="margin:0"><img src="file:///{png.replace(chr(92), "/")}" style="width:100%"></body></html>'
    return render(img, name)

SUP = {"A": ["Kamen i Cement d.o.o.", "Drvo Plus d.o.o.", "Elektro Servis d.o.o.", "Boja i Lak d.o.o."],
       "B": ["Northfield Timber Ltd", "Brightline Electrical Ltd", "Harbor Glass Supply"],
       "C": ["Celik Gradnja d.o.o.", "Staklo Centar d.o.o.", "Krov Majstor d.o.o."]}

invs = {}
k = 0
for L, num in (("A", lambda i: f"2026-{400+i:04d}"), ("B", lambda i: f"INV-{10200+i*7}"), ("C", lambda i: f"F-2026/{100+i*3:03d}")):
    for j in range(8):
        k += 1
        day = random.randint(2, 27)
        invs[k] = make(k, SUP[L][j % len(SUP[L])], L, f"2026-11-{day:02d}", num(k))

def clone(src, k_new, **kw):
    c = dict(invs[src]); c["i"] = k_new; c.update(kw); return c

invs[25] = clone(3, 25)            # exact duplicate of 03
invs[26] = clone(11, 26)           # duplicate of 11
invs[27] = clone(19, 27)           # duplicate of 19
c = clone(5, 28); c["rows"] = list(c["rows"]); c["net"] = c["net"] + Decimal("100.00"); c["vat"] = q(c["net"] * Decimal("0.25")); c["total"] = c["net"] + c["vat"]
c["rows"][0] = (c["rows"][0][0], c["rows"][0][1], c["rows"][0][2], c["rows"][0][3] + Decimal("100.00")); invs[28] = c  # conflict with 05
invs[32] = make(32, SUP["A"][0], "A", "2026-11-14", "2026-0932", extra_total=10)  # sum mismatch
invs[33] = make(33, SUP["A"][1], "A", "2027-03-01", "2026-0933")                 # date in the future (stops being "future" after 1 Mar 2027: change the date then)
invs[29] = make(29, SUP["A"][2], "A", "2026-11-16", "2026-0929")                 # image only
invs[30] = make(30, SUP["B"][0], "B", "2026-11-18", "INV-10930")                 # image only

for i in sorted(list(invs) + [31]):
    name = f"inv_{i:02d}"
    if i in (29, 30):
        shot(html(invs[i]), name)
    elif i == 31:
        render("""<!DOCTYPE html><html><head><meta charset="utf-8"></head><body style="font-family:Arial;margin:40px"><h2>Zidar Brzi obrt</h2>
<p>Doc ref 77-A<br>Amount 99.00 EUR<br>Paid on 2026-11-03</p></body></html>""", name)
    else:
        render(html(invs[i]), name)

with open(os.path.join(OUT, "ground_truth.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["file", "supplier", "invoice_number", "issue_date", "net", "vat", "total", "currency", "parse_status", "parse_flags", "note"])
    for i in range(1, 34):
        name = f"inv_{i:02d}.pdf"
        if i in (29, 30):
            w.writerow([name, "", "", "", "", "", "", "", "needs_review", "no_text_layer", "image-only PDF"]); continue
        if i == 31:
            w.writerow([name, "Zidar Brzi obrt", "", "", "", "", "", "EUR", "needs_review", "unknown_layout", "unknown layout (supplier and currency are still found)"]); continue
        v = invs[i]
        status, flags, note = "ok", "", ""
        if i == 32: status, flags, note = "needs_review", "sum_mismatch", "total is 10.00 higher than net+vat"
        if i == 33: status, flags, note = "needs_review", "date_out_of_range", "issue date in the future"
        if i == 25: note = "duplicate of inv_03"
        if i == 26: note = "duplicate of inv_11"
        if i == 27: note = "duplicate of inv_19"
        if i == 28: note = "conflict with inv_05 (same supplier and number, different total)"
        cur = "EUR"
        w.writerow([name, v["supplier"], v["number"], v["date"], v["net"], v["vat"], v["total"], cur, status, flags, note])
print("done", len(os.listdir(OUT)))
