"""K033 synthetic test set: 15 PDFs (BOL, AWB, POD in two layouts each, plus duplicate, image-only and unknown type).
All companies are made up and marked SAMPLE. Port and airport codes are real public codes (UN/LOCODE, IATA).
Container and AWB numbers get valid check digits computed here (ISO 6346, AWB mod 7); two are made wrong on purpose.
Needs Microsoft Edge (headless print-to-pdf); no extra Python packages."""
import csv, os, subprocess

S = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(S, "sample-docs")
WORK = os.path.join(S, "_work")  # intermediate html and png (git-ignored)
os.makedirs(OUT, exist_ok=True)
os.makedirs(WORK, exist_ok=True)
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

# ---- check digits -------------------------------------------------------------------------------
def _letter_values():
    v, m = 10, {}
    for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        if v % 11 == 0: v += 1
        m[ch] = v; v += 1
    return m
LV = _letter_values()

def iso6346_check(first10):
    s = 0
    for i, ch in enumerate(first10):
        s += (LV[ch] if ch.isalpha() else int(ch)) * (2 ** i)
    return (s % 11) % 10

def container(owner3, cat, serial6, wrong=False):
    d = iso6346_check(owner3 + cat + serial6)
    if wrong: d = (d + 4) % 10
    return f"{owner3}{cat}{serial6}{d}"

def awb(prefix, serial7, wrong=False):
    d = int(serial7) % 7
    if wrong: d = (d + 3) % 7
    return f"{prefix}-{serial7}{d}"

if __name__ == "__main__":
    # sanity checks against the worked examples in the architecture (section 3)
    assert iso6346_check("CSQU305438") == 3, "CSQU3054383"
    assert int("8114074") % 7 == 3

# ---- documents ----------------------------------------------------------------------------------
CSS = ("<style>body{font-family:Arial,sans-serif;font-size:11pt;margin:36px}table{border-collapse:collapse;width:100%}"
       "td,th{border:1px solid #888;padding:5px;text-align:left;vertical-align:top}th{background:#eee}.r{text-align:right}"
       "h2{margin:0}small{color:#555}</style>")

MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
def d_b(d): return f"{d[8:10]} {MON[int(d[5:7]) - 1]} {d[0:4]}"      # 02 Dec 2026
def d_dmy(d): return f"{d[8:10]}/{d[5:7]}/{d[0:4]}"                 # 02/12/2026
def d_dot(d): return f"{d[8:10]}.{d[5:7]}.{d[0:4]}"                 # 02.12.2026

def bol_html(b):
    cont = b["containers"]
    if b["layout"] == "A":
        rows = "".join(f"<tr><td>{c}</td></tr>" for c in cont)
        return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Bill of Lading</title>{CSS}</head><body>
<h2>BILL OF LADING</h2><p><b>B/L No.:</b> {b['number']}</p>
<table><tr><td><b>Shipper</b><br>{b['shipper']}</td><td><b>Consignee</b><br>{b['consignee']}</td></tr>
<tr><td><b>Port of loading</b><br>{b['pol']}</td><td><b>Port of discharge</b><br>{b['pod']}</td></tr>
<tr><td><b>Vessel / Voyage</b><br>{b['vessel']} / {b['voyage']}</td><td><b>Date of issue</b><br>{b['date']}</td></tr></table>
<p><b>Container numbers</b></p><table>{rows}</table>
<p><b>Number of packages:</b> {b['packages']}<br><b>Gross weight:</b> {b['gross']} KGS</p>
<p><small>Synthetic data, not a real document.</small></p></body></html>"""
    rows = "".join(f"<tr><td>{i + 1}</td><td>{c}</td></tr>" for i, c in enumerate(cont))
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Ocean B/L</title>{CSS}</head><body>
<h3>OCEAN BILL OF LADING (ORIGINAL)</h3>
<table><tr><th>Booking / BL reference</th><td>{b['number']}</td><th>Issued</th><td>{d_b(b['date'])}</td></tr></table><br>
<table><tr><th>Exporter</th><td>{b['shipper']}</td></tr><tr><th>Notify party / receiver</th><td>{b['consignee']}</td></tr>
<tr><th>Load</th><td>{b['pol']}</td></tr><tr><th>Discharge</th><td>{b['pod']}</td></tr>
<tr><th>Carrying vessel</th><td>{b['vessel']}, voyage {b['voyage']}</td></tr></table><br>
<table><tr><th>#</th><th>Equipment</th></tr>{rows}</table>
<p>Total: {b['packages']} packages, gross {b['gross']} kg</p>
<p><small>Synthetic data, not a real document.</small></p></body></html>"""

def awb_html(a):
    if a["layout"] == "A":
        return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Air Waybill</title>{CSS}</head><body>
<h2>AIR WAYBILL</h2><p><b>AWB No.:</b> {a['number']}</p>
<table><tr><td><b>Shipper</b><br>{a['shipper']}</td><td><b>Consignee</b><br>{a['consignee']}</td></tr>
<tr><td><b>Airport of departure</b><br>{a['origin']}</td><td><b>Airport of destination</b><br>{a['destination']}</td></tr>
<tr><td><b>Date</b><br>{d_dmy(a['date'])}</td><td><b>No. of pieces</b><br>{a['pieces']}</td></tr>
<tr><td><b>Gross weight</b><br>{a['gross']} kg</td><td><b>Chargeable weight</b><br>{a['chargeable']} kg</td></tr></table>
<p><small>Synthetic data, not a real document.</small></p></body></html>"""
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Air Cargo Waybill</title>{CSS}</head><body>
<h3>AIR CARGO WAYBILL</h3>
<table><tr><th>Waybill</th><td>{a['number']}</td><th>Issue date</th><td>{a['date']}</td></tr>
<tr><th>From</th><td>{a['origin']}</td><th>To</th><td>{a['destination']}</td></tr></table><br>
<table><tr><th>Sender</th><td>{a['shipper']}</td></tr><tr><th>Receiver</th><td>{a['consignee']}</td></tr></table><br>
<table><tr><th>Pcs</th><th>Gross (kg)</th><th>Chargeable (kg)</th></tr><tr><td>{a['pieces']}</td><td>{a['gross']}</td><td>{a['chargeable']}</td></tr></table>
<p><small>Synthetic data, not a real document.</small></p></body></html>"""

def pod_html(p):
    note = f"<p><b>Exception note:</b> {p['note']}</p>" if p["note"] else ""
    if p["layout"] == "A":
        return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Proof of Delivery</title>{CSS}</head><body>
<h2>PROOF OF DELIVERY</h2><p><b>Shipment reference:</b> {p['ref']}</p>
<table><tr><td><b>Delivered</b><br>{p['date']} {p['time']}</td><td><b>Received by</b><br>{p['receiver']}</td></tr>
<tr><td><b>Pieces received</b><br>{p['pieces']}</td><td><b>Condition</b><br>{p['condition']}</td></tr></table>{note}
<p><small>Synthetic data, not a real document.</small></p></body></html>"""
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Delivery receipt</title>{CSS}</head><body>
<h3>DELIVERY RECEIPT</h3>
<table><tr><th>Ref. (B/L or AWB)</th><td>{p['ref']}</td></tr><tr><th>Delivery date and time</th><td>{d_dot(p['date'])} at {p['time']}</td></tr>
<tr><th>Signed by</th><td>{p['receiver']}</td></tr><tr><th>Quantity delivered</th><td>{p['pieces']} pcs</td></tr>
<tr><th>Goods condition</th><td>{p['condition']}</td></tr></table>{note}
<p><small>Synthetic data, not a real document.</small></p></body></html>"""

def packing_html():
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Packing list</title>{CSS}</head><body>
<h2>PACKING LIST</h2><p>Seller: SAMPLE Alpha Trading Ltd<br>Buyer: SAMPLE Eastport Retail</p>
<table><tr><th>Carton</th><th>Description</th><th>Qty</th></tr><tr><td>1</td><td>Ceramic mugs</td><td>240</td></tr>
<tr><td>2</td><td>Ceramic plates</td><td>120</td></tr><tr><td>3</td><td>Glass bowls</td><td>60</td></tr></table>
<p>Net weight 410 kg. No transport details on this document.</p><p><small>Synthetic data, not a real document.</small></p></body></html>"""

def noText_html():
    return awb_html(dict(layout="A", number="811-81140743", shipper="SAMPLE Zephyr Exports", consignee="SAMPLE Yarrow Imports",
                         origin="ZAG", destination="AMS", date="2026-12-09", pieces=6, gross=88, chargeable=100))

def render(htmlstr, name):
    h = os.path.join(WORK, name + ".html")
    open(h, "w", encoding="utf-8").write(htmlstr)
    pdf = os.path.join(OUT, name + ".pdf")
    subprocess.run([EDGE, "--headless", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={pdf}", "file:///" + h.replace("\\", "/")],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
    return pdf

def shot(htmlstr, name):
    h = os.path.join(WORK, name + "_src.html")
    open(h, "w", encoding="utf-8").write(htmlstr)
    png = os.path.join(WORK, name + ".png")
    subprocess.run([EDGE, "--headless", "--disable-gpu", f"--screenshot={png}", "--window-size=900,700", "file:///" + h.replace("\\", "/")],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
    img = f'<!DOCTYPE html><html><body style="margin:0"><img src="file:///{png.replace(chr(92), "/")}" style="width:100%"></body></html>'
    return render(img, name)

# ---- data ---------------------------------------------------------------------------------------
BOLS = {
    "bol_01": dict(layout="A", number="SMPL26120101", shipper="SAMPLE Alpha Trading Ltd", consignee="SAMPLE Eastport Retail",
                   pol="NLRTM Rotterdam", pod="HRRJK Rijeka", vessel="MV SAMPLE STAR", voyage="226E",
                   containers=[container("SMP", "U", "100234")], packages=420, gross=18400, date="2026-12-02"),
    "bol_02": dict(layout="A", number="SMPL26120102", shipper="SAMPLE Brightwave Foods", consignee="SAMPLE Fjord Hardware",
                   pol="DEHAM Hamburg", pod="SIKOP Koper", vessel="MV SAMPLE WAVE", voyage="227W",
                   containers=[container("SMP", "U", "204518", wrong=True)], packages=310, gross=12750, date="2026-12-03"),
    "bol_03": dict(layout="B", number="SMPL26120103", shipper="SAMPLE Corvus Components", consignee="SAMPLE Garnet Pharma",
                   pol="CNSHA Shanghai", pod="BEANR Antwerp", vessel="MV SAMPLE HORIZON", voyage="228E",
                   containers=[container("SMP", "U", "305771"), container("SMP", "U", "305782")], packages=96, gross=9120, date="2026-12-04"),
    "bol_04": dict(layout="B", number="SMPL26120104", shipper="SAMPLE Delta Textiles", consignee="SAMPLE Harbor Home",
                   pol="SGSIN Singapore", pod="ITGOA Genoa", vessel="MV SAMPLE ANCHOR", voyage="229W",
                   containers=[container("SMP", "U", "406930")], packages=1250, gross=21800, date="2026-12-05"),
}
AWBS = {
    "awb_01": dict(layout="A", number=awb("811", "8114074"), shipper="SAMPLE Alpha Trading Ltd", consignee="SAMPLE Eastport Retail",
                   origin="ZAG", destination="FRA", date="2026-12-02", pieces=12, gross=340, chargeable=360),
    "awb_02": dict(layout="A", number=awb("811", "8120091"), shipper="SAMPLE Brightwave Foods", consignee="SAMPLE Fjord Hardware",
                   origin="AMS", destination="JFK", date="2026-12-03", pieces=4, gross=75, chargeable=80),
    "awb_03": dict(layout="B", number=awb("811", "8133356", wrong=True), shipper="SAMPLE Corvus Components", consignee="SAMPLE Garnet Pharma",
                   origin="HKG", destination="DXB", date="2026-12-04", pieces=30, gross=620, chargeable=650),
    "awb_04": dict(layout="B", number=awb("811", "8140283"), shipper="SAMPLE Delta Textiles", consignee="SAMPLE Harbor Home",
                   origin="LHR", destination="SIN", date="2026-12-06", pieces=8, gross=210, chargeable=230),
}
PODS = {
    "pod_01": dict(layout="A", ref=BOLS["bol_01"]["number"], date="2026-12-12", time="14:30", receiver="J. Sample (SAMPLE Eastport Retail)",
                   pieces=420, condition="clean", note=""),
    "pod_02": dict(layout="A", ref=AWBS["awb_01"]["number"], date="2026-12-04", time="09:10", receiver="K. Example (SAMPLE Eastport Retail)",
                   pieces=12, condition="clean", note=""),
    "pod_03": dict(layout="B", ref=BOLS["bol_03"]["number"], date="2026-12-14", time="11:45", receiver="L. Sample (SAMPLE Garnet Pharma)",
                   pieces=94, condition="exception", note="2 packages missing at unloading"),
    "pod_04": dict(layout="B", ref="SMPL26129999", date="2026-12-15", time="16:05", receiver="M. Example (SAMPLE Harbor Home)",
                   pieces=50, condition="clean", note=""),
}

# ---- build files and ground truth ---------------------------------------------------------------
GT = []  # file_name, doc_type, doc_number, reference_number, shipper, consignee, origin, destination, pieces, gross_weight_kg, issue_date, exp_status, exp_flags
def gt(f, t, num, ref, sh, co, o, d, pc, g, dt, st, fl):
    GT.append([f, t, num, ref, sh, co, o, d, pc, g, dt, st, fl])

def bol_gt(f, b, st, fl):
    gt(f, "bol", b["number"], "", b["shipper"], b["consignee"], b["pol"][:5], b["pod"][:5], b["packages"], b["gross"], b["date"], st, fl)

for k, b in BOLS.items():
    render(bol_html(b), k)
    bol_gt(k + ".pdf", b, "needs_review" if k == "bol_02" else "ok", "container_check_digit" if k == "bol_02" else "")
for k, a in AWBS.items():
    render(awb_html(a), k)
    gt(k + ".pdf", "awb", a["number"], "", a["shipper"], a["consignee"], a["origin"], a["destination"], a["pieces"], a["gross"], a["date"],
       "needs_review" if k == "awb_03" else "ok", "awb_check_digit" if k == "awb_03" else "")
for k, p in PODS.items():
    render(pod_html(p), k)
    st, fl = "ok", ""
    if k == "pod_03": st, fl = "needs_review", "pieces_mismatch"
    if k == "pod_04": st, fl = "needs_review", "orphan_pod"
    gt(k + ".pdf", "pod", "", p["ref"], "", p["receiver"], "", "", p["pieces"], "", p["date"], st, fl)
# duplicate: same B/L content as bol_01 under another file name (sorts after bol_01)
render(bol_html(BOLS["bol_01"]), "bol_05")
bol_gt("bol_05.pdf", BOLS["bol_01"], "duplicate", "")
# duplicate detection is by doc_type + doc_number; dup_of in the Sheet holds the file name of the first copy
# image-only PDF, unknown type
shot(noText_html(), "notext_01")
gt("notext_01.pdf", "", "", "", "", "", "", "", "", "", "", "needs_review", "no_text_layer")
render(packing_html(), "other_01")
gt("other_01.pdf", "unknown", "", "", "", "", "", "", "", "", "", "needs_review", "unknown_doc_type")

with open(os.path.join(OUT, "ground_truth.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["file_name", "doc_type", "doc_number", "reference_number", "shipper", "consignee", "origin", "destination", "pieces",
                "gross_weight_kg", "issue_date", "exp_status", "exp_flags"])
    w.writerows(GT)
print("done", len(GT), "files; pdfs:", len([x for x in os.listdir(OUT) if x.endswith(".pdf")]))

# "perfect reader" fixture: what Parse output would emit if the model read every text PDF exactly right (used by tests/rules.test.js)
import json
def rec(file, t, **kw):
    r = dict(file_name=file, doc_type=t, doc_number=None, reference_number=None, shipper=None, consignee=None, origin=None, destination=None,
             pieces=None, gross_weight_kg=None, chargeable_weight_kg=None, issue_date=None, containers=[], condition=None,
             exception_note=None, parse_flags=[], llm_model="test")
    r.update(kw); return r
PERFECT = []
for k, b in BOLS.items():
    PERFECT.append(rec(k + ".pdf", "bol", doc_number=b["number"], shipper=b["shipper"], consignee=b["consignee"], origin=b["pol"][:5], destination=b["pod"][:5],
                       pieces=b["packages"], gross_weight_kg=b["gross"], issue_date=b["date"], containers=b["containers"]))
for k, a in AWBS.items():
    PERFECT.append(rec(k + ".pdf", "awb", doc_number=a["number"], shipper=a["shipper"], consignee=a["consignee"], origin=a["origin"],
                       destination=a["destination"], pieces=a["pieces"], gross_weight_kg=a["gross"], chargeable_weight_kg=a["chargeable"], issue_date=a["date"]))
for k, p in PODS.items():
    PERFECT.append(rec(k + ".pdf", "pod", reference_number=p["ref"], consignee=p["receiver"], pieces=p["pieces"], issue_date=p["date"],
                       condition=p["condition"], exception_note=p["note"] or None))
b = BOLS["bol_01"]
PERFECT.append(rec("bol_05.pdf", "bol", doc_number=b["number"], shipper=b["shipper"], consignee=b["consignee"], origin=b["pol"][:5], destination=b["pod"][:5],
                   pieces=b["packages"], gross_weight_kg=b["gross"], issue_date=b["date"], containers=b["containers"]))
PERFECT.append(rec("other_01.pdf", "unknown"))
json.dump(PERFECT, open(os.path.join(OUT, "perfect_parse.json"), "w", encoding="utf-8"), indent=1)
