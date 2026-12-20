// Runs code/apply_rules.js outside n8n with a "perfect reader" fixture and checks the status of every document against ground_truth.csv.
// Usage: node tests/rules.test.js   (from the package folder)
const fs = require('fs'), path = require('path');
const root = path.resolve(__dirname, '..');
const code = fs.readFileSync(path.join(root, 'code', 'apply_rules.js'), 'utf8');
const parsed = JSON.parse(fs.readFileSync(path.join(root, 'data', 'sample-docs', 'perfect_parse.json'), 'utf8'));
const gt = fs.readFileSync(path.join(root, 'data', 'sample-docs', 'ground_truth.csv'), 'utf8').trim().split(/\r?\n/).slice(1).map(l => l.split(','));
function run(parsedItems, sheetRows) {
  const fn = new Function('$input', '$', '$now', code);
  return fn({ all: () => sheetRows.map(json => ({ json })) }, () => ({ all: () => parsedItems.map(json => ({ json })) }),
    { toFormat: () => '2026-12-20 12:00:00' }).map(i => i.json);
}
let fail = 0;
const t = (name, ok, extra) => { if (!ok) fail++; console.log((ok ? 'PASS ' : 'FAIL ') + name + (extra ? ' ' + extra : '')); };

// 1. check digit examples from the architecture
const probe = (n, type) => run([{ file_name: 'x.pdf', doc_type: type, doc_number: type === 'awb' ? n : 'B1', shipper: 's', consignee: 'c', origin: type === 'awb' ? 'ZAG' : 'NLRTM',
  destination: type === 'awb' ? 'FRA' : 'HRRJK', pieces: 1, gross_weight_kg: 10, chargeable_weight_kg: 10, issue_date: '2026-12-01', containers: type === 'bol' ? [n] : [], parse_flags: [] }], [])[0];
t('ISO 6346 CSQU3054383 valid', !probe('CSQU3054383', 'bol').flags.includes('container'));
t('ISO 6346 CSQU3054384 invalid', probe('CSQU3054384', 'bol').flags.includes('container_check_digit'));
t('ISO 6346 bad format', probe('ABC123', 'bol').flags.includes('container_format'));
t('AWB 811-81140743 valid', probe('811-81140743', 'awb').status === 'ok');
t('AWB 811-81140744 invalid', probe('811-81140744', 'awb').flags.includes('awb_check_digit'));
t('AWB short', probe('811-1234', 'awb').flags.includes('awb_format'));

// 2. full set, empty Sheet: every status as in ground truth
const rows = run(parsed, []);
for (const g of gt) {
  const r = rows.find(x => x.file_name === g[0]);
  if (!r) { t(g[0] + ' (no text layer never reaches the rules)', g[1] === ''); continue; }
  const flagsOk = !g[12] || g[12].split(';').every(f => r.flags.split(', ').includes(f));
  t(g[0] + ' -> ' + r.status + (r.flags ? ' [' + r.flags + ']' : ''), r.status === g[11] && flagsOk);
}
t('no false ok', rows.every(r => { const g = gt.find(x => x[0] === r.file_name); return r.status !== 'ok' || g[11] === 'ok'; }));

// 3. second pass with the first pass in the Sheet: nothing new is ok
const sheet = rows.filter(r => r.status !== 'error');
const rows2 = run(parsed, sheet);
t('run 2: no new ok', rows2.every(r => r.status !== 'ok'), JSON.stringify(rows2.map(r => r.status)));
t('run 2: all with a number are duplicate', rows2.filter(r => r.doc_number || r.reference_number).every(r => r.status === 'duplicate'));

// 4. invalid and empty input
t('empty input', run([], []).length === 0);
const bad = run([{ file_name: 'bad.pdf', doc_type: null, parse_flags: ['invalid_llm_output'], containers: [] }], [])[0];
t('invalid LLM output -> needs_review', bad.status === 'needs_review' && bad.flags.includes('invalid_llm_output'));
console.log(fail ? fail + ' FAILED' : 'ALL PASSED');
process.exit(fail ? 1 : 0);
