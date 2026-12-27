// Expand lines: the item rows of one order for the order_lines tab; order_id on every row (K012 v0.4).
// Runs for every status. Incomplete or invalid items are written exactly as they were sent,
// so the person who reviews the order can see them. Nothing is filtered or corrected here.
// A quantity that is a whole number of at least 1 goes out as a number, so SUM works in the Sheet;
// any other quantity (0, -5, 2.5, empty) stays the text that was sent.
// Output: one item with all rows, so "Save lines" writes them in one request (all or none).
const ATTRS = ['item_type', 'size', 'color', 'material', 'finish', 'packaging'];
// column order of the order_lines tab
const COLUMNS = ['order_id', 'line_no', ...ATTRS, 'qty', 'customer', 'delivery_date', 'submitted_at'];

function sheetQty(q) {
  return /^[1-9]\d{0,14}$/.test(String(q)) ? Number(q) : q;
}

function expandLines(o) {
  return (o.lines || []).map((l) => {
    const row = { order_id: o.order_id, line_no: l.line_no };
    ATTRS.forEach((a) => (row[a] = l[a]));
    row.qty = sheetQty(l.qty);
    row.customer = o.customer;
    row.delivery_date = o.delivery_date;
    row.submitted_at = o.submitted_at;
    return row;
  });
}

if (typeof $execution === 'undefined') {
  // loaded by node tests
  module.exports = { expandLines, COLUMNS };
} else {
  const rows = expandLines($('Check duplicate').first().json);
  return [{ json: { values: rows.map((r) => COLUMNS.map((c) => r[c])) } }];
}
