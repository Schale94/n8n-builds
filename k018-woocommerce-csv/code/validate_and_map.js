// K018: validate a supplier CSV and map it to the WooCommerce product import schema.
// n8n Code node, mode "Run Once for All Items". Pure JavaScript, no network.
// Rules R00-R08 are documented in README. The core below is also run by tests/run_ground_truth.js.

const REQUIRED_COLUMNS = ['item_no', 'title', 'category', 'price', 'qty', 'weight_kg', 'hs_code', 'origin', 'description'];
const WC_COLUMNS = ['Type', 'SKU', 'Name', 'Published', 'Regular price', 'In stock?', 'Stock', 'Weight (kg)', 'Categories', 'Description', 'Commodity code (HS code)', 'Country of origin', 'meta:k018_review'];
const REPORT_COLUMNS = ['row', 'sku', 'rule', 'action', 'detail'];
const CHUNK_SIZE = 1000; // rows per WooCommerce import file (smaller uploads are safer)

// Neutralise spreadsheet formulas in free-text fields (CSV opened in Excel or Sheets).
function safeText(value) {
  const s = String(value === undefined || value === null ? '' : value);
  return /^[=+\-@\t\r]/.test(s) ? "'" + s : s;
}

function csvCell(value) {
  const s = String(value === undefined || value === null ? '' : value);
  return /[",\r\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
}

function toCsv(columns, rows) {
  const lines = [columns.join(',')];
  for (const r of rows) lines.push(columns.map((c) => csvCell(r[c])).join(','));
  return lines.join('\r\n') + '\r\n';
}

function processRows(inputRows) {
  if (!inputRows.length) throw new Error('The CSV has no data rows.');
  // Normalise header names: trim surrounding spaces (String.trim also removes a byte-order mark).
  const rows = inputRows.map((r) => Object.fromEntries(Object.entries(r).map(([k, v]) => [k.trim(), v])));
  const present = Object.keys(rows[0]);
  const missing = REQUIRED_COLUMNS.filter((c) => !present.includes(c));
  if (missing.length) throw new Error('Missing required columns: ' + missing.join(', '));

  const get = (row, key) => String(row[key] === undefined || row[key] === null ? '' : row[key]).trim();
  const errors = []; // {row, sku, rule, action, detail}
  const wcRows = [];
  const seenSkus = new Set();
  const counts = {};
  let rejected = 0;
  let flagged = 0;

  rows.forEach((row, index) => {
    const n = index + 1; // data row number (header not counted)
    const sku = get(row, 'item_no');
    const title = get(row, 'title');
    const category = get(row, 'category');
    const price = get(row, 'price');
    const qty = get(row, 'qty');
    const weight = get(row, 'weight_kg');
    const hs = get(row, 'hs_code').replace(/\s+/g, '');
    const origin = get(row, 'origin').toUpperCase();
    const description = get(row, 'description');

    const hits = []; // {rule, action, detail}
    const hit = (rule, action, detail) => hits.push({ rule, action, detail });

    // Reject rules
    if (!sku) hit('R00_missing_sku', 'reject', '');
    else if (seenSkus.has(sku.toLowerCase())) hit('R01_duplicate_sku', 'reject', sku);
    if (!title) hit('R02_empty_name', 'reject', '');
    if (!/^\d+(\.\d{1,2})?$/.test(price) || Number(price) <= 0) hit('R03_invalid_price', 'reject', price);

    // Flag rules (row is imported as draft with a review note)
    let hsOut = hs;
    if (!hs) hit('R04_hs_missing', 'flag', '');
    else if (!/^\d{6,14}$/.test(hs)) {
      hit('R05_hs_invalid', 'flag', hs);
      hsOut = '';
    }
    let originOut = origin;
    if (!/^[A-Z]{2}$/.test(origin)) {
      hit('R06_origin_invalid', 'flag', origin);
      originOut = '';
    }
    let stock = qty;
    if (!/^\d+$/.test(qty)) {
      hit('R07_invalid_qty', 'flag', qty);
      stock = '0';
    }
    if (!category) hit('R08_category_missing', 'flag', '');

    for (const h of hits) {
      errors.push({ row: n, sku: safeText(sku), rule: h.rule, action: h.action, detail: safeText(h.detail) });
      counts[h.rule] = (counts[h.rule] || 0) + 1;
    }

    const isRejected = hits.some((h) => h.action === 'reject');
    const isFlagged = !isRejected && hits.length > 0;
    if (isRejected) {
      rejected += 1;
      return;
    }
    seenSkus.add(sku.toLowerCase());
    if (isFlagged) flagged += 1;
    wcRows.push({
      'Type': 'simple',
      'SKU': sku,
      'Name': safeText(title),
      'Published': isFlagged ? '-1' : '1',
      'Regular price': price,
      'In stock?': Number(stock) > 0 ? '1' : '0',
      'Stock': stock,
      'Weight (kg)': weight,
      'Categories': safeText(category),
      'Description': safeText(description),
      'Commodity code (HS code)': hsOut,
      'Country of origin': originOut,
      'meta:k018_review': isFlagged ? hits.map((h) => h.rule.replace(/^R\d+_/, '')).join(';') : '',
    });
  });

  // Split the import rows into files of CHUNK_SIZE rows, each with its own header.
  const wcParts = [];
  for (let i = 0; i < wcRows.length; i += CHUNK_SIZE) wcParts.push(toCsv(WC_COLUMNS, wcRows.slice(i, i + CHUNK_SIZE)));

  const summary = {
    total_rows: rows.length,
    rows_in_wc_import: wcRows.length,
    wc_import_files: wcParts.length,
    rows_per_file: CHUNK_SIZE,
    rows_rejected: rejected,
    rows_flagged_as_draft: flagged,
    rule_hits: counts,
  };
  return { wcRows, errors, summary, wcParts, reportCsv: toCsv(REPORT_COLUMNS, errors) };
}

// ---- n8n wrapper (not used by the Node test harness) ----
const result = processRows($input.all().map((item) => item.json));
const binary = {};
const total = String(result.wcParts.length).padStart(3, '0');
for (let i = 0; i < result.wcParts.length; i++) {
  const part = String(i + 1).padStart(3, '0');
  binary['wc_import_' + part] = await this.helpers.prepareBinaryData(Buffer.from(result.wcParts[i], 'utf8'), 'wc_import_' + part + '_of_' + total + '.csv', 'text/csv');
}
binary.error_report = await this.helpers.prepareBinaryData(Buffer.from(result.reportCsv, 'utf8'), 'error_report.csv', 'text/csv');
binary.summary = await this.helpers.prepareBinaryData(Buffer.from(JSON.stringify(result.summary, null, 2), 'utf8'), 'summary.json', 'application/json');
return [{ json: result.summary, binary }];
