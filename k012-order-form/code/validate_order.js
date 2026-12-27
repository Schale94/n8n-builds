// Validate order: source of truth for the "Validate order" Code node (K012 v0.3).
// Pure rules, no LLM. Tested outside n8n by tests/rules.test.js.
// An item is six attributes (values come from the `lookups` tab of the Sheet) plus a quantity.

const ATTRS = ['item_type', 'size', 'color', 'material', 'finish', 'packaging'];
const MAX_QTY = 500;
const MAX_ITEMS = 5;

function str(v) {
  return v === undefined || v === null ? '' : String(v).trim();
}

function todayInZagreb(now) {
  return now.toLocaleDateString('sv-SE', { timeZone: 'Europe/Zagreb' }); // YYYY-MM-DD
}

function hashString(s) {
  let h = 5381;
  for (let i = 0; i < s.length; i++) h = ((h << 5) + h + s.charCodeAt(i)) | 0;
  return (h >>> 0).toString(16);
}

// Text that Sheets could treat as a formula (formula injection).
function startsWithFormulaChar(s) {
  return /^[=+\-@]/.test(s);
}

// rows of the lookups tab (one object per row, one key per attribute) -> { attr: [values] }
function buildLookups(rows) {
  const out = {};
  ATTRS.forEach((a) => {
    out[a] = [];
    (rows || []).forEach((r) => {
      const v = str(r && r[a]);
      if (v !== '' && !out[a].includes(v)) out[a].push(v);
    });
  });
  return out;
}

function validateOrder(form, ctx) {
  const lookups = ctx.lookups;
  const now = ctx.now;
  const flags = [];
  const flag = (name, line) => flags.push(line ? `${name}@L${line}` : name);

  const lines = [];
  for (let n = 1; n <= MAX_ITEMS; n++) {
    const attrs = ATTRS.map((a) => str(form[`Item ${n} ${a}`]));
    const qtyStr = str(form[`Item ${n} qty`]);
    // empty items are skipped; the n8n form sends an empty number field as "0", so a lone 0 counts as empty
    if (attrs.every((v) => v === '') && (qtyStr === '' || Number(qtyStr) === 0)) continue;
    lines.push({ form_line: n, attrs, qtyStr });
  }

  let totalQty = 0;
  for (const l of lines) {
    const n = l.form_line;
    const complete = l.attrs.every((v) => v !== '') && l.qtyStr !== '';
    const q = Number(l.qtyStr);
    if (!complete) {
      flag('partial_item', n);
      if (l.qtyStr !== '' && Number.isInteger(q) && q >= 1 && q <= MAX_QTY) totalQty += q;
      continue;
    }
    if (!Number.isInteger(q) || q < 1) flag('qty_invalid', n);
    else if (q > MAX_QTY) flag('qty_over_limit', n);
    else totalQty += q;
    l.attrs.forEach((v, i) => {
      if (!lookups[ATTRS[i]].includes(v)) flag('value_not_in_lookups', n);
    });
  }

  if (lines.length === 0) flag('no_items');

  const dd = str(form['Delivery date']);
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(dd);
  let dateOk = false;
  if (m) {
    const d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]));
    dateOk = d.getUTCFullYear() === +m[1] && d.getUTCMonth() === +m[2] - 1 && d.getUTCDate() === +m[3];
  }
  if (!dateOk) flag('delivery_date_invalid');
  else if (dd < todayInZagreb(now)) flag('delivery_date_past');

  const company = str(form['Company']);
  const note = str(form['Note']);
  if (startsWithFormulaChar(company) || startsWithFormulaChar(note)) flag('formula_like_text');

  const itemsKey = lines.map((l) => [...l.attrs, l.qtyStr].map((x) => x.toLowerCase()).join('|')).join('#');
  const itemsHash = lines.length ? hashString(itemsKey) : '';

  const uniq = [...new Set(flags)].sort();
  const orderId = `ORD-${todayInZagreb(now).replace(/-/g, '')}-${ctx.executionId}`;
  return {
    order_id: orderId,
    submitted_at: now.toISOString(),
    customer: company,
    email: str(form['Email']),
    phone: str(form['Phone']),
    delivery_date: dd,
    note,
    item_count: lines.length,
    total_qty: totalQty,
    status: uniq.length === 0 ? 'ok' : 'needs_review',
    flags: uniq.join(';'),
    items_hash: itemsHash,
    // line_no is the item number on the form, the same number the flags use (partial_item@L3)
    lines: lines.map((l) => {
      const o = { line_no: l.form_line };
      ATTRS.forEach((a, k) => (o[a] = l.attrs[k]));
      o.qty = l.qtyStr;
      return o;
    }),
  };
}

// --- n8n Code node entry (skipped when loaded by node tests) ---
if (typeof $execution === 'undefined') {
  // loaded by node tests
  module.exports = { validateOrder, buildLookups, startsWithFormulaChar, hashString, ATTRS };
} else {
  const safe = (name) => {
    try {
      return $(name).first().json;
    } catch (e) {
      return {};
    }
  };
  let rows = [];
  try {
    rows = $('Read lookups').all().map((i) => i.json);
  } catch (e) {
    rows = [];
  }
  // Page 1 and page 2 of the form
  const form = Object.assign({}, safe('Order form'), safe('Order items'));
  const out = validateOrder(form, {
    lookups: buildLookups(rows),
    now: new Date(),
    executionId: $execution.id,
  });
  return [{ json: out }];
}
