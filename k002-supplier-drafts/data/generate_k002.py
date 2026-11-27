"""K002 synthetic data generator (seeded, stdlib only, no network).

Writes CSVs (events, suppliers, requests, templates) and ground_truth.json
into the output directory given as the first argument (default: ./out).
All people, companies and addresses are invented; supplier e-mails use the
reserved domain example.test, so no real recipient can exist.
"""
import csv
import json
import os
import random
import sys

SEED = 20261127
rng = random.Random(SEED)
out = sys.argv[1] if len(sys.argv) > 1 else "out"
os.makedirs(out, exist_ok=True)

N_EVENTS, N_SUPPLIERS, N_REQUESTS = 40, 25, 120

first = ["Ana", "Marko", "Iva", "Luka", "Maja", "Petar", "Sara", "Tomislav", "Nina", "Jakov", "Lea", "Filip", "Mia", "David", "Elena", "Karlo"]
last = ["Horvat", "Kovač", "Babić", "Marić", "Jurić", "Novak", "Šimić", "Đurđević", "Perić", "Božić", "Knežević", "Vuković"]
venues = ["Villa Aurelia", "Stone Garden", "Lakeside Hall", "Old Mill Estate", "Sea Terrace", "Vineyard House", "Pine Hill Lodge", "Harbour Pavilion"]
categories = ["florist", "caterer", "photographer", "band", "decor", "transport", "cake"]
sup_words = ["Bloom", "Table", "Lens", "Groove", "Linen", "Ride", "Sweet", "Petal", "Feast", "Frame"]

events = []
for i in range(1, N_EVENTS + 1):
    couple = f"{rng.choice(first)} {rng.choice(last)} & {rng.choice(first)} {rng.choice(last)}"
    date = f"2027-{rng.randint(4, 10):02d}-{rng.randint(1, 28):02d}"
    events.append({"event_id": f"E{i:03d}", "couple": couple, "event_date": date,
                   "venue": rng.choice(venues), "guest_count": rng.randint(40, 180)})
# special characters in names (scenario 6)
events[3]["couple"] = 'Ivan "Ivo" O\'Brien & Šime Đurđević'
events[7]["couple"] = "<b>Test</b> & Lea Žnidarić"
events[11]["couple"] = "Mia & Čedomir; Ćosić, ##"
# two events with an invalid date
events[20]["event_date"] = "31.06.2027"
events[21]["event_date"] = ""

suppliers = []
for i in range(1, N_SUPPLIERS + 1):
    cat = categories[(i - 1) % len(categories)]
    name = f"{rng.choice(sup_words)} {cat.capitalize()} Studio {i}"
    suppliers.append({"supplier_id": f"S{i:03d}", "name": name, "category": cat,
                      "email": f"contact{i}@example.test", "language": "en"})
suppliers[5]["email"] = "not-an-email"
suppliers[6]["email"] = ""

templates = [
    {"template_key": "availability", "subject": "Availability on {{event_date}} - {{couple}}",
     "body": "Hello {{supplier_name}},\n\nAre you available on {{event_date}} at {{venue}} for about {{guest_count}} guests ({{couple}})?\n\nKind regards"},
    {"template_key": "quote", "subject": "Quote request - {{couple}}",
     "body": "Hello {{supplier_name}},\n\nPlease send a quote for {{couple}}, {{event_date}}, {{venue}}, {{guest_count}} guests.\n\nKind regards"},
    {"template_key": "confirm", "subject": "Booking confirmation - {{event_date}}",
     "body": "Hello {{supplier_name}},\n\nWe confirm {{couple}} on {{event_date}} at {{venue}}.\n\nKind regards"},
    {"template_key": "details", "subject": "Final details - {{couple}}",
     "body": "Hello {{supplier_name}},\n\nFinal guest count for {{couple}} is {{guest_count}} ({{event_date}}, {{venue}}).\n\nKind regards"},
]
tkeys = [t["template_key"] for t in templates]

bad_events = {"E021", "E022"}
bad_sup = {"S006", "S007"}
good_events = [e["event_id"] for e in events if e["event_id"] not in bad_events]
good_sups = [s["supplier_id"] for s in suppliers if s["supplier_id"] not in bad_sup]

plan = (["unknown_event"] * 3 + ["unknown_supplier"] * 3 + ["unknown_template"] * 2 +
        ["bad_supplier_email"] * 2 + ["bad_event_date"] * 2)
already = 4  # requests already drafted, must be skipped
kinds = plan + ["already_drafted"] * already
kinds += ["ok"] * (N_REQUESTS - len(kinds))
rng.shuffle(kinds)

requests = []
errors = {}
expected = 0
for i, kind in enumerate(kinds, 1):
    ev, su, tk = rng.choice(good_events), rng.choice(good_sups), rng.choice(tkeys)
    status, draft_id = "new", ""
    if kind == "unknown_event":
        ev = "E999"
    elif kind == "unknown_supplier":
        su = "S999"
    elif kind == "unknown_template":
        tk = "missing_template"
    elif kind == "bad_supplier_email":
        su = rng.choice(sorted(bad_sup))
    elif kind == "bad_event_date":
        ev = rng.choice(sorted(bad_events))
    elif kind == "already_drafted":
        status, draft_id = "drafted", f"seed-draft-{i:03d}"
    if kind == "ok":
        expected += 1
    elif kind != "already_drafted":
        errors[kind] = errors.get(kind, 0) + 1
    requests.append({"request_id": f"R{i:03d}", "event_id": ev, "supplier_id": su,
                     "template_key": tk, "status": status, "draft_id": draft_id, "drafted_at": ""})


def write(name, rows):
    with open(os.path.join(out, name), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


write("events.csv", events)
write("suppliers.csv", suppliers)
write("requests.csv", requests)
write("templates.csv", templates)
truth = {"seed": SEED, "requests_total": N_REQUESTS, "status_new": N_REQUESTS - already,
         "already_drafted_skipped": already, "expected_drafts": expected,
         "expected_errors_total": sum(errors.values()), "expected_errors_by_reason": errors}
with open(os.path.join(out, "ground_truth.json"), "w", encoding="utf-8") as f:
    json.dump(truth, f, indent=2)
print(json.dumps(truth, indent=2))
