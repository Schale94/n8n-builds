// Node "Build rows" (Code, run once for all items).
// Combines the decisions with the Drive upload results (same order as the items that were uploaded)
// and returns one Sheet row per invoice. A failed upload becomes status "error".
const dec = $('Decide duplicates').all();
let ups = [];
try { ups = $('Upload to Drive').all(); } catch (e) { ups = []; }
const linkByFile = {};
let idx = 0;
const now = new Date().toISOString();
const rows = [];
for (const d of dec) {
  const j = d.json;
  let status = j.status;
  const flags = j.flags ? String(j.flags).split(';').filter(Boolean) : [];
  let link = j.drive_link;
  if (j.action === 'upload') {
    const u = ups[idx++];
    if (u && u.json && u.json.webViewLink) { link = u.json.webViewLink; linkByFile[(j.gmail_message_id || '') + '|' + j.fileName] = link; }
    else { status = 'error'; flags.push('upload_failed'); }
  }
  rows.push({ j, status, flags, link });
}
const v = x => (x === null || x === undefined ? '' : x);
return rows.map(r => ({ json: {
  received_at: now, gmail_message_id: r.j.gmail_message_id || 'form-test', file_name: r.j.fileName, supplier: r.j.supplier,
  invoice_number: r.j.invoice_number, issue_date: r.j.issue_date, net: v(r.j.net), vat: v(r.j.vat), total: v(r.j.total),
  currency: r.j.currency, status: r.status, flags: r.flags.join(';'),
  drive_link: r.j.action === 'skip' ? (r.link || linkByFile[r.j.ref] || '') : r.link,
  dup_of: r.j.dup_of, dup_key: r.j.dup_key
} }));
