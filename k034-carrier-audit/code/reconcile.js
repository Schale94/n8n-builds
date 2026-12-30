// Compare one carrier invoice with the shipments that were sent. No LLM, amounts in cents.
const cfg = $('Config').first().json;
const shipmentRows = $('Read shipments CSV').all().map((i) => i.json).filter((r, i) => i === 0 || Object.values(r).some((v) => String(v ?? '').trim()));
const invoiceRows = $('Read invoice CSV').all().map((i) => i.json);
const history = ($input.first().json.values || []).slice(1);
const runId = String($execution.id);

const text = (v) => (v === undefined || v === null ? '' : String(v).trim());
const safe = (v) => text(v).replace(/[^A-Za-z0-9 _.-]/g, '').slice(0, 40);
const cents = (v) => {
  const t = text(v).replace(/^-\s+/, '-');
  return /^-?\d+(\.\d{1,2})?$/.test(t) ? Math.round(parseFloat(t) * 100) : null;
};
const money = (c) => (c === null ? '' : c / 100);
const stop = (code, message) => [{ json: { proceed: false, code, message } }];
const invoiceKey = (v) => text(v).replace(/^0+/, '');

const gids = ['exceptions', 'ready_to_bill', 'charges', 'runs'].map((t) => Number(cfg['gid_' + t]));
if (gids.some((g) => !Number.isInteger(g) || g < 0) || new Set(gids).size !== 4) return stop('config_tabs', 'Config needs four different tab ids (the number after gid= in the address of each tab). Nothing was written.');

// 1. File checks. Any failure stops the run before anything is written.
const need = ['shipment_id', 'tracking_number', 'client', 'ship_date', 'expected_cost'];
if (!shipmentRows.length || !Object.keys(shipmentRows[0]).length) return stop('empty_shipments', 'The shipments file has no rows.');
const missing = need.filter((c) => !(c in shipmentRows[0]));
if (missing.length) return stop('shipments_columns', 'The shipments file is missing: ' + missing.join(', ') + '. Are the two files swapped?');

const COL = { date: 5, number: 6, total: 11, lead: 14, tracking: 21, category: 35, cls: 44, code: 45, description: 46, net: 53 };
const cells = invoiceRows.map((r) => (Array.isArray(r.row) ? r.row : Object.values(r)));
if (!cells.length || !cells[0].length) return stop('empty_invoice', 'The invoice file has no rows.');
const badWidth = cells.findIndex((r) => r.length !== Number(cfg.invoice_columns));
if (badWidth >= 0) return stop('invoice_columns', `Invoice row ${badWidth + 1} has ${cells[badWidth].length} columns, expected ${cfg.invoice_columns}. Are the two files swapped?`);

const lines = cells.map((r, i) => {
  const at = (k) => text(r[COL[k] - 1]);
  return { line: i + 1, date: at('date'), number: at('number'), total: at('total'), tracking: at('tracking'),
    key: at('lead') || at('tracking'), category: at('category').toUpperCase(), cls: at('cls').toUpperCase(), code: at('code') || at('description'),
    description: at('description'), raw: at('net'), amount: cents(at('net')) };
});
const invoice = lines[0].number;
if (!invoice) return stop('invoice_number', 'The invoice number is empty.');
if (lines.some((l) => l.number !== invoice)) return stop('several_invoices', 'The file contains more than one invoice. Upload one invoice at a time.');
if (lines.some((l) => l.total !== lines[0].total)) return stop('invoice_total', 'The invoice total is not the same on every row.');
const stated = cents(lines[0].total);
if (stated === null) return stop('invoice_total', 'The invoice total cannot be read.');
if (history.some((h) => invoiceKey(h[1]) === invoiceKey(invoice))) return stop('already_processed', `Invoice ${safe(invoice)} was already processed. Nothing was written.`);
const unreadable = lines.filter((l) => l.amount === null).map((l) => l.line);
if (unreadable.length) return stop('unreadable_amount', `The amount cannot be read in ${unreadable.length} invoice row(s): ${unreadable.slice(0, 10).join(', ')}${unreadable.length > 10 ? ', ...' : ''}. Correct the file and send it again. Nothing was written.`);
const charged = lines.reduce((sum, l) => sum + l.amount, 0);
if (charged !== stated) return stop('invoice_total', `The charges add up to ${money(charged)}, the invoice says ${money(stated)}. Nothing was written.`);

// 2. Group the charges per shipment (lead number, or the tracking number when there is no lead).
const BASE = new Set(['FRT', 'FSC']);
const chargeKey = (tracking, code, amount) => `${tracking}|${code}|${amount}`;
const billedBefore = new Set();
const chargesBefore = new Set();
for (const h of history) {
  if (text(h[4])) billedBefore.add(text(h[4]));
  if (text(h[5])) {
    billedBefore.add(text(h[5]));
    chargesBefore.add(chargeKey(text(h[5]), text(h[6]), cents(h[10])));
  }
}
const shipments = new Map();
const results = [];
for (const s of shipmentRows) {
  const key = text(s.tracking_number);
  if (!key) { results.push({ key: '', shipment: s, expected: cents(s.expected_cost), billed: null, flags: ['missing_tracking'] }); continue; }
  if (!shipments.has(key)) shipments.set(key, []);
  shipments.get(key).push(s);
}
const groups = new Map();
for (const l of lines) {
  const flag = !l.key ? 'missing_tracking' : /^\d(\.\d+)?E\+?\d+$/i.test(l.key) ? 'invalid_tracking' : null;
  if (flag) {
    results.push({ key: l.key, shipment: null, expected: null, billed: l.amount, flags: [flag] });
    continue;
  }
  if (!groups.has(l.key)) groups.set(l.key, []);
  groups.get(l.key).push(l);
}

// 3. Rules.
for (const [key, group] of groups) {
  const flags = new Set();
  const found = shipments.get(key) || [];
  const seen = new Set();
  for (const l of group) {
    const k = chargeKey(l.tracking, l.code, l.amount);
    if (seen.has(k) || chargesBefore.has(k)) flags.add('duplicate_charge');
    seen.add(k);
    if (l.category === 'ADJ') flags.add('correction');
    if (l.amount < 0) flags.add('credit');
    else if (!BASE.has(l.cls)) flags.add('surcharge');
  }
  if (billedBefore.has(key) || group.some((l) => billedBefore.has(l.tracking))) flags.add('previously_billed');
  if (!found.length) flags.add('not_in_shipments');
  if (found.length > 1) flags.add('duplicate_shipment');
  let expected = null;
  if (found.length === 1) {
    expected = cents(found[0].expected_cost);
    if (expected === null || expected < 0) { expected = null; flags.add('missing_expected_cost'); }
  }
  const billed = group.reduce((sum, l) => sum + l.amount, 0);
  if (expected !== null && !flags.has('previously_billed')
    && Math.abs(billed - expected) > Math.round(Number(cfg.tolerance) * 100)) flags.add('cost_difference');
  results.push({ key, shipment: found.length === 1 ? found[0] : null, ids: found.map((s) => text(s.shipment_id)).join(', '), expected, billed, flags: [...flags] });
}
const notBilled = [...shipments.keys()].filter((k) => !groups.has(k)).flatMap((k) => shipments.get(k));

// 4. Control total. Nothing may disappear between the invoice and the result.
const ok = results.filter((r) => !r.flags.length);
const review = results.filter((r) => r.flags.length);
const sum = (list) => list.reduce((t, r) => t + (r.billed || 0), 0);
if (sum(ok) + sum(review) !== charged) return stop('control_total', 'Internal check failed: the result does not add up to the invoice rows.');

// 5. One atomic request for all four tabs. Text goes as stringValue, never as a formula.
const cell = (v) => (v === '' || v === null || v === undefined ? {} : { userEnteredValue: typeof v === 'number' ? { numberValue: v } : { stringValue: String(v) } });
const append = (sheetId, rows) => ({ appendCells: { sheetId: Number(sheetId), fields: 'userEnteredValue', rows: rows.map((r) => ({ values: r.map(cell) })) } });
const client = (r) => text(r.shipment && r.shipment.client);
const shipmentId = (r) => r.ids || text(r.shipment && r.shipment.shipment_id);
const exceptions = review.map((r) => [runId, invoice, r.key, shipmentId(r), client(r), money(r.expected), money(r.billed),
  r.expected === null || r.billed === null ? '' : money(r.billed - r.expected), r.flags.join(', '), '']);
const ready = ok.map((r) => [runId, invoice, r.key, shipmentId(r), client(r), money(r.billed), cfg.currency]);
const charges = lines.map((l) => [runId, invoice, l.date, l.line, l.key, l.tracking, l.code, l.description, l.cls, l.category, money(l.amount), l.raw]);
const run = [[runId, invoice, lines[0].date, ok.length, review.length, notBilled.length, money(sum(ok)), money(sum(review)), money(charged), money(stated),
  notBilled.map((s) => text(s.shipment_id)).join(', ')]];
const requests = [append(cfg.gid_exceptions, exceptions), append(cfg.gid_ready_to_bill, ready), append(cfg.gid_charges, charges), append(cfg.gid_runs, run)]
  .filter((r) => r.appendCells.rows.length);
const message = `Invoice ${safe(invoice)}: ${ok.length} ready to bill, ${review.length} to review, ${notBilled.length} not on this invoice. `
  + `Charges: ${money(charged).toFixed(2)} ${safe(cfg.currency)}, equal to the invoice total.`;
return [{ json: { proceed: true, code: 'ok', message, body: { requests }, results: results.map((r) => ({ key: r.key, flags: r.flags, billed: r.billed })), not_billed: notBilled.map((s) => text(s.tracking_number)) } }];
