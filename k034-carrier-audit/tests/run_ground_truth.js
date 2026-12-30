// Runs code/reconcile.js outside n8n against data/ground_truth.csv. Usage: node tests/run_ground_truth.js
const fs = require('fs'), path = require('path');
const root = path.join(__dirname, '..');
const read = (f) => fs.readFileSync(path.join(root, 'data', f), 'utf8').trim().split(/\r?\n/).map((l) => l.split(','));
const withHeader = (rows) => rows.slice(1).map((r) => Object.fromEntries(rows[0].map((h, i) => [h, r[i] ?? ''])));
const fn = new Function('$', '$input', '$execution', fs.readFileSync(path.join(root, 'code', 'reconcile.js'), 'utf8'));
const cfg = { tolerance: 0.5, currency: 'USD', invoice_columns: 270, gid_exceptions: 1, gid_ready_to_bill: 2, gid_charges: 3, gid_runs: 4 };
const HEAD = [['run_id']];
let failed = 0, passed = 0;
const check = (name, got, want) => { const ok = JSON.stringify(got) === JSON.stringify(want); ok ? passed++ : failed++; if (!ok) console.log('FAIL', name, 'got', got, 'want', want); };
function run(ship, inv, history = HEAD, config = cfg) {
  const nodes = { Config: [config], 'Read shipments CSV': ship, 'Read invoice CSV': inv };
  const wrap = (a) => a.map((json) => ({ json }));
  return fn((n) => ({ first: () => wrap(nodes[n])[0], all: () => wrap(nodes[n]) }), { first: () => ({ json: { values: history } }) }, { id: 'test' })[0].json;
}
const ship = (f) => withHeader(read(f)), inv = (f) => read(f).map((row) => ({ row }));
const rowsOf = (out, gid) => (out.body.requests.find((r) => r.appendCells.sheetId === gid)?.appendCells.rows || []).map((r) => r.values.map((c) => c.userEnteredValue ? Object.values(c.userEnteredValue)[0] : ''));
const truth = withHeader(read('ground_truth.csv'));
function compare(name, out) {
  const got = [...out.results.map((r) => [r.key, r.flags.length ? 'needs_review' : 'ok', [...r.flags].sort().join(';')]), ...out.not_billed.map((k) => [k, 'not_billed', ''])];
  const want = truth.filter((t) => t.invoice === name).map((t) => [t.tracking_number, t.status, t.flags]);
  const key = (r) => r.join('|');
  check(name + ' cases', got.map(key).sort(), want.map(key).sort());
}
const a = run(ship('shipments_a.csv'), inv('invoice_a.csv'));
compare('A', a); console.log(a.message);
const history = [...HEAD, ...rowsOf(a, 3)];
const b = run(ship('shipments_b.csv'), inv('invoice_b.csv'), history);
compare('B', b); console.log(b.message);
check('A again', run(ship('shipments_a.csv'), inv('invoice_a.csv'), history).code, 'already_processed');
const lost = history.map((r, i) => (i ? r.map((v, c) => (c === 1 ? String(v).replace(/^0+/, '') : v)) : r));
check('A again, leading zeros lost', run(ship('shipments_a.csv'), inv('invoice_a.csv'), lost).code, 'already_processed');
check('wrong total', run(ship('shipments_b.csv'), inv('invoice_c_wrong_total.csv')).code, 'invoice_total');
const broken = run(ship('shipments_a.csv'), inv('invoice_e_unreadable_amount.csv'));
check('one unreadable amount refuses the invoice', [broken.code, broken.proceed, 'body' in broken, broken.message.includes(': 47.')], ['unreadable_amount', false, false, true]);
const partly = inv('invoice_b.csv').filter((r, i) => i !== 1); partly[4] = { row: [...partly[4].row] }; partly[4].row[52] = '6,00';
check('unreadable amount and a missing row', run(ship('shipments_b.csv'), partly, history).code, 'unreadable_amount');
check('missing row', run(ship('shipments_b.csv'), inv('invoice_b.csv').filter((r, i) => i !== 1), history).code, 'invoice_total');
check('250 columns', run(ship('shipments_b.csv'), inv('invoice_d_250_columns.csv')).code, 'invoice_columns');
check('swapped', run(withHeader(read('invoice_a.csv')), inv('shipments_a.csv')).code, 'shipments_columns');
check('empty shipments', run([{}], inv('invoice_a.csv')).code, 'empty_shipments');
const two = inv('invoice_b.csv'); two[1] = { row: [...two[1].row] }; two[1].row[5] = '99';
check('two invoices', run(ship('shipments_b.csv'), two).code, 'several_invoices');
check('empty invoice', run(ship('shipments_b.csv'), [{}]).code, 'empty_invoice');
check('tab ids not set', run(ship('shipments_b.csv'), inv('invoice_b.csv'), HEAD, { ...cfg, gid_charges: -1 }).code, 'config_tabs');
check('same tab id twice', run(ship('shipments_b.csv'), inv('invoice_b.csv'), HEAD, { ...cfg, gid_charges: 4 }).code, 'config_tabs');
const blank = [...ship('shipments_b.csv'), Object.fromEntries(Object.keys(ship('shipments_b.csv')[0]).map((k) => [k, '']))];
check('blank shipment row ignored', run(blank, inv('invoice_b.csv'), history).message, b.message);
const lower = inv('invoice_b.csv'); lower[0] = { row: [...lower[0].row] }; lower[0].row[34] = 'Adj';
check('category in any case', run(ship('shipments_b.csv'), lower, history).results[0].flags, ['correction']);
const ready = rowsOf(a, 2), exc = rowsOf(a, 1);
check('formula text stays a string', a.body.requests[1].appendCells.rows.some((r) => r.values[4].userEnteredValue.stringValue === '=1+1'), true);
check('A counts', [ready.length, exc.length, a.not_billed.length], [29, 12, 2]);
check('A sheet columns', [exc, ready, rowsOf(a, 3), rowsOf(a, 4)].map((t) => t[0].length), [10, 7, 12, 11]);
check('duplicate shipment shows both ids', exc.find((r) => r[8] === 'duplicate_shipment')[3], 'S-035, S-036');
console.log(`${passed} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
