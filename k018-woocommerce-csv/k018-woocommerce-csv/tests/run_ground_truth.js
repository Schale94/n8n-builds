// Test harness: runs the Code node core against the synthetic catalog and compares
// the report with ground_truth.csv (per row and rule: precision and recall).
// Usage: node tests/run_ground_truth.js   (from the build folder)
const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const src = fs.readFileSync(path.join(root, 'code', 'validate_and_map.js'), 'utf8');
const core = src.split('// ---- n8n wrapper')[0];
const processRows = new Function(core + '\nreturn processRows;')();

// Minimal RFC 4180 parser (quoted fields, doubled quotes).
function parseCsv(text) {
  const rows = [];
  let row = [];
  let cell = '';
  let q = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (q) {
      if (ch === '"' && text[i + 1] === '"') { cell += '"'; i++; }
      else if (ch === '"') q = false;
      else cell += ch;
    } else if (ch === '"') q = true;
    else if (ch === ',') { row.push(cell); cell = ''; }
    else if (ch === '\n') { row.push(cell.replace(/\r$/, '')); rows.push(row); row = []; cell = ''; }
    else cell += ch;
  }
  if (cell.length || row.length) { row.push(cell); rows.push(row); }
  const header = rows.shift();
  return rows.filter((r) => r.length > 1 || r[0] !== '').map((r) => Object.fromEntries(header.map((h, i) => [h, r[i] === undefined ? '' : r[i]])));
}

const dataDir = path.join(root, 'data');
const catalog = parseCsv(fs.readFileSync(path.join(dataDir, 'supplier_catalog_synthetic.csv'), 'utf8'));
const truth = parseCsv(fs.readFileSync(path.join(dataDir, 'ground_truth.csv'), 'utf8'));

const t0 = Date.now();
const result = processRows(catalog);
const ms = Date.now() - t0;

const key = (r) => `${r.row}|${r.rule}`;
const expected = new Set(truth.map(key));
const actual = new Set(result.errors.map(key));
const rules = [...new Set(truth.map((t) => t.rule))].sort();
let ok = true;
console.log(`Rows: ${catalog.length}; processed in ${ms} ms`);
console.log('rule                      expected  found  missed  false_pos');
for (const rule of rules) {
  const e = truth.filter((t) => t.rule === rule).map(key);
  const a = result.errors.filter((x) => x.rule === rule).map(key);
  const missed = e.filter((k) => !actual.has(k)).length;
  const fp = a.filter((k) => !expected.has(k)).length;
  if (missed || fp) ok = false;
  console.log(`${rule.padEnd(26)}${String(e.length).padStart(8)}${String(a.length).padStart(7)}${String(missed).padStart(8)}${String(fp).padStart(11)}`);
}
const extraRules = result.errors.filter((x) => !rules.includes(x.rule));
if (extraRules.length) { ok = false; console.log('Unexpected rules:', extraRules.slice(0, 3)); }

// Action check and output consistency
const actionMismatch = truth.filter((t) => {
  const f = result.errors.find((x) => key(x) === key(t));
  return f && f.action !== t.expected_action;
}).length;
const rejectedRows = new Set(truth.filter((t) => t.expected_action === 'reject').map((t) => t.row));
const expectedImport = catalog.length - rejectedRows.size;
console.log(`Action mismatches: ${actionMismatch}`);
console.log(`Import rows: ${result.wcRows.length} (expected ${expectedImport}); rejected ${result.summary.rows_rejected}; flagged ${result.summary.rows_flagged_as_draft}`);
const skus = result.wcRows.map((r) => r.SKU);
console.log(`Duplicate SKUs in import file: ${skus.length - new Set(skus).size}`);
if (actionMismatch || result.wcRows.length !== expectedImport || skus.length !== new Set(skus).size) ok = false;

// Chunking check: every part has a header, at most CHUNK_SIZE data rows, and parts add up to all import rows.
const partRows = result.wcParts.map((p) => p.split('\r\n').filter((l) => l.length).length - 1);
const partsOk = partRows.every((n) => n >= 1 && n <= 1000) && partRows.reduce((a, b) => a + b, 0) === result.wcRows.length
  && result.wcParts.every((p) => p.startsWith('Type,SKU,Name,'));
console.log(`Import files: ${result.wcParts.length}; rows per file: ${partRows.join(', ')}; chunking ${partsOk ? 'OK' : 'FAIL'}`);
if (!partsOk) ok = false;

// Header normalisation check: BOM and spaces around header names are tolerated.
const first = catalog[0];
const odd = [Object.fromEntries(Object.entries(first).map(([k, v], i) => [(i === 0 ? '\uFEFF' : i === 3 ? ' ' : '') + k + (i === 3 ? ' ' : ''), v]))];
let headerOk = true;
try { headerOk = processRows(odd).summary.total_rows === 1; } catch (e) { headerOk = false; }
console.log(`Header with BOM and spaces: ${headerOk ? 'OK' : 'FAIL'}`);
if (!headerOk) ok = false;

fs.writeFileSync(path.join(root, 'tests', 'last_run_summary.json'), JSON.stringify({ ok, summary: result.summary }, null, 2));
console.log(ok ? 'RESULT: PASS (recall and precision 100% on all rules)' : 'RESULT: FAIL');
process.exit(ok ? 0 : 1);
