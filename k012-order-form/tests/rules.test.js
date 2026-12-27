// Rules test outside n8n (node, no packages): node tests/rules.test.js
// Every case from data/ground_truth.csv goes through validate_order.js, check_duplicate.js and
// expand_lines.js, in file order, with a simulated `orders` tab (recent rows) in between.
const fs = require('fs');
const path = require('path');
const { validateOrder, buildLookups, ATTRS } = require('../code/validate_order.js');
const { checkDuplicate, readRows } = require('../code/check_duplicate.js');
const { expandLines, COLUMNS } = require('../code/expand_lines.js');
const { buildTemplateData } = require('../code/build_template_data.js');
const { buildItemFields } = require('../code/build_item_fields.js');

const root = path.join(__dirname, '..');
const csvLines = fs.readFileSync(path.join(root, 'data', 'lookups.csv'), 'utf8').trim().split(/\r?\n/);
const lkHeader = csvLines.shift().split(',');
const lookupRows = csvLines.map((l) => Object.fromEntries(l.split(',').map((v, i) => [lkHeader[i], v])));
const lookups = buildLookups(lookupRows);
const DUP_WINDOW_MIN = 10;
const rows = fs.readFileSync(path.join(root, 'data', 'ground_truth.csv'), 'utf8').trim().split(/\r?\n/);
const header = rows.shift().split(',');
const truth = rows.map((r) => Object.fromEntries(r.split(',').map((v, i) => [header[i], v])));

const NOW = new Date('2026-12-21T18:00:00+01:00');
let pass = 0;
let fail = 0;
const check = (name, ok, detail) => {
  if (ok) pass++;
  else {
    fail++;
    console.log(`FAIL ${name}: ${detail}`);
  }
};

// What the customer sent, item by item, read straight from the payload (not through the rules)
function sentItems(form) {
  const out = [];
  for (let n = 1; n <= 5; n++) {
    const values = [...ATTRS.map((a) => String(form[`Item ${n} ${a}`])), String(form[`Item ${n} qty`])];
    if (values.some((v) => v !== '')) out.push([String(n), ...values].join('|'));
  }
  return out.join('#');
}

function runSet(label, startTime, expectDupAll) {
  const recent = runSet.recent;
  truth.forEach((t, idx) => {
    const form = JSON.parse(fs.readFileSync(path.join(root, 'data', 'orders', t.case_id + '.json'), 'utf8'));
    const now = new Date(startTime.getTime() + idx * 20000); // 20 s apart
    let o = validateOrder(form, { lookups, now, executionId: 1000 + idx });
    o = checkDuplicate(o, recent, now, DUP_WINDOW_MIN);
    recent.push({ submitted_at: o.submitted_at, email: o.email, items_hash: o.items_hash });

    let expStatus = t.expected_status;
    let expFlags = t.expected_flags === '' ? [] : t.expected_flags.split(';');
    if (expectDupAll && o.items_hash) {
      expFlags = [...new Set([...expFlags, 'possible_duplicate'])];
      expStatus = 'needs_review';
    }
    expFlags.sort();
    const name = `${label} ${t.case_id}`;
    check(name + ' status', o.status === expStatus, `${o.status} != ${expStatus}`);
    check(name + ' flags', o.flags === expFlags.join(';'), `${o.flags} != ${expFlags.join(';')}`);
    check(name + ' item_count', o.item_count === Number(t.item_count), `${o.item_count} != ${t.item_count}`);
    check(name + ' total_qty', o.total_qty === Number(t.total_qty), `${o.total_qty} != ${t.total_qty}`);
    const pdf = o.status === 'ok';
    const expPdf = expectDupAll ? false : t.expects_pdf === 'true';
    check(name + ' pdf', pdf === expPdf, `${pdf} != ${expPdf}`);
    const written = expandLines(o);
    const got = written.map((r) => [r.line_no, ...ATTRS.map((a) => r[a]), r.qty].join('|')).join('#');
    check(name + ' item rows', got === sentItems(form) && written.every((r) => r.order_id === o.order_id), got);
    check(name + ' order_id', /^ORD-20261221-\d+$/.test(o.order_id), o.order_id);
  });
}
runSet.recent = [];

runSet('run1', NOW, false);
// Run 2: the same set 3 minutes later (inside the 10 minute window): everything non-empty is a duplicate
runSet('run2', new Date(NOW.getTime() + 3 * 60 * 1000), true);
// Run 3: 60 minutes later: window expired, behaves like run 1 again
runSet('run3-expired', new Date(NOW.getTime() + 60 * 60 * 1000), false);

// Extra unit checks (not part of the frozen ground truth)
const base = JSON.parse(fs.readFileSync(path.join(root, 'data', 'orders', 'v1_one_item.json'), 'utf8'));
let o = validateOrder({ ...base, 'Delivery date': '2027-02-30' }, { lookups, now: NOW, executionId: 1 });
check('invalid calendar date', o.flags === 'delivery_date_invalid', o.flags);
o = validateOrder({ ...base, Company: '@evil' }, { lookups, now: NOW, executionId: 1 });
check('formula in company', o.flags === 'formula_like_text', o.flags);
o = validateOrder({ ...base, 'Delivery date': '2026-12-21' }, { lookups, now: NOW, executionId: 1 });
check('delivery today is allowed', o.status === 'ok', o.flags);
o = validateOrder({ ...base, 'Item 1 qty': undefined }, { lookups, now: NOW, executionId: 1 });
check('missing qty is partial', o.flags === 'partial_item@L1', o.flags);

// dynamic lookups: a value added to the lookups is accepted, removing it flags the order again
const extended = buildLookups([...lookupRows, { color: 'magenta' }]);
o = validateOrder({ ...base, 'Item 1 color': 'magenta' }, { lookups: extended, now: NOW, executionId: 1 });
check('new lookup value accepted', o.status === 'ok', o.flags);
o = validateOrder({ ...base, 'Item 1 color': 'magenta' }, { lookups, now: NOW, executionId: 1 });
check('removed lookup value flagged', o.flags === 'value_not_in_lookups@L1', o.flags);
// the n8n form sends an empty number field as "0": unused items must not become partial items
const zeros = {};
for (let n = 2; n <= 5; n++) { ATTRS.forEach((a) => (zeros[`Item ${n} ${a}`] = '')); zeros[`Item ${n} qty`] = '0'; }
o = validateOrder({ ...base, ...zeros }, { lookups, now: NOW, executionId: 1 });
check('unused items with qty 0 are skipped', o.status === 'ok' && o.item_count === 1, o.flags + ' ' + o.item_count);
o = validateOrder({ ...base, 'Item 2 qty': '5' }, { lookups, now: NOW, executionId: 1 });
check('qty without attributes is partial', o.flags === 'partial_item@L2', o.flags);
// the n8n form sends an empty quantity as "0", so an item with attributes and no quantity is qty_invalid there
o = validateOrder({ ...base, 'Item 1 qty': '0' }, { lookups, now: NOW, executionId: 1 });
check('attributes with an empty form quantity', o.flags === 'qty_invalid@L1' && expandLines(o).length === 1, o.flags);
// flags, item rows and the PDF table use the same item number, also after an empty item
const gap = JSON.parse(fs.readFileSync(path.join(root, 'data', 'orders', 'v6_gap_in_middle.json'), 'utf8'));
o = validateOrder({ ...gap, 'Item 3 size': '' }, { lookups, now: NOW, executionId: 1 });
check('line_no matches the flag', o.flags === 'partial_item@L3' && expandLines(o)[1].line_no === 3, o.flags);
const req = buildTemplateData(validateOrder(gap, { lookups, now: NOW, executionId: 1 })).requests;
const marker = (k) => req.find((r) => r.replaceAllText.containsText.text === `{{${k}}}`).replaceAllText.replaceText;
check('PDF row = item number', marker('l1_qty') === '30' && marker('l2_qty') === '' && marker('l3_qty') === '40', marker('l3_qty'));
check('PDF markers', req.length === 4 + 5 * 7, String(req.length));
// duplicate check: another e-mail or other items is no duplicate; an unreadable orders tab goes to a person
o = validateOrder(base, { lookups, now: NOW, executionId: 1 });
const prev = { row_number: 2, submitted_at: NOW.toISOString(), email: o.email, items_hash: o.items_hash };
check('same order is a duplicate', checkDuplicate(o, [prev], NOW, 10).flags === 'possible_duplicate', '');
check('other e-mail is no duplicate', checkDuplicate(o, [{ ...prev, email: 'x@example.com' }], NOW, 10).status === 'ok', '');
check('other items are no duplicate', checkDuplicate(o, [{ ...prev, items_hash: 'x' }], NOW, 10).status === 'ok', '');
check('earlier error row still counts', checkDuplicate(o, [{ ...prev, status: 'error' }], NOW, 10).status === 'needs_review', '');
const unread = checkDuplicate(o, readRows([{ order_id: 'input passed on' }]), NOW, 10);
check('unreadable orders tab', unread.status === 'needs_review' && unread.flags === 'duplicate_check_failed', unread.flags);
check('empty orders tab is a normal read', checkDuplicate(o, readRows([{}]), NOW, 10).status === 'ok', '');
// the quantity cell: a number when it is a whole number of at least 1, otherwise the text that was sent
const qtyCell = (q) => expandLines({ lines: [{ line_no: 1, qty: q }] })[0].qty;
check('valid quantity is a number', qtyCell('24') === 24 && qtyCell('501') === 501, typeof qtyCell('24'));
['0', '-5', '2.5', '', '1e3', '007'].forEach((q) => check(`quantity "${q}" stays text`, qtyCell(q) === q, typeof qtyCell(q)));
// page 2
const fields = buildItemFields(lookupRows);
check('page 2 fields', fields.length === 35 && fields.filter((f) => f.requiredField).length === 7, String(fields.length));
let thrown = '';
try { buildItemFields([{}]); } catch (e) { thrown = e.message; }
check('empty lookups tab is an error', thrown.includes('item_type'), thrown);
check('order_lines columns', COLUMNS.join() === Object.keys(expandLines(validateOrder(base, { lookups, now: NOW, executionId: 1 }))[0]).join(), COLUMNS.join());
check('six attributes', ATTRS.length === 6, String(ATTRS.length));

console.log(`${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
