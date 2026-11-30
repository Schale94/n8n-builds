// Node "Split files" (Code, run once for all items).
// One item per PDF attachment. Gmail trigger items carry attachments as binary properties
// (attachment_0, attachment_1, ...); the form trigger carries uploaded files. Non-PDF files are skipped.
const out = [];
for (const item of $input.all()) {
  const mid = (item.json && item.json.id) ? String(item.json.id) : '';
  const ts = (item.json && item.json.date) ? (Date.parse(item.json.date) || 0) : 0;
  for (const key of Object.keys(item.binary || {})) {
    const b = item.binary[key];
    const name = String(b.fileName || key);
    if (!(String(b.mimeType || '') === 'application/pdf' || /\.pdf$/i.test(name))) continue;
    out.push({ json: { fileName: name, gmail_message_id: mid, received_ts: ts }, binary: { data: b } });
  }
}
if (!out.length) throw new Error('No PDF attachments in submission');
// oldest message first, so the earliest copy of an invoice is the original and later copies are duplicates
out.sort((a, b) => (a.json.received_ts - b.json.received_ts) || (a.json.gmail_message_id + a.json.fileName).localeCompare(b.json.gmail_message_id + b.json.fileName));
return out;
