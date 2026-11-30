// Node "Decide duplicates" (Code, run once for all items).
// Input: rows already in the Sheet (from "Read existing rows"). Parsed invoices come from "Parse invoice".
// duplicate = same supplier + invoice number + total as a known row (PDF is not uploaded again).
// conflict  = same supplier + invoice number, different total (needs_review, uploaded).
// Files without a complete key (no text layer, unknown layout) cannot be matched and are always uploaded.
const parsed = $('Parse invoice').all();
const split = $('Split files').all();
const sn = k => k.split('|').slice(0, 2).join('|');
const complete = k => { const p = String(k || '').split('|'); return p.length === 3 && !!p[0] && !!p[1] && !!p[2]; };
const known = new Map();
const byNum = new Map();
for (const it of $input.all()) {
  const r = it.json;
  if (!r.dup_key || r.status === 'duplicate' || r.status === 'error' || !r.drive_link || !complete(r.dup_key)) continue;
  if (!known.has(r.dup_key)) known.set(r.dup_key, { file: r.file_name, id: (r.gmail_message_id || '') + '|' + r.file_name, link: r.drive_link });
  if (!r.dup_of && !byNum.has(sn(r.dup_key))) byNum.set(sn(r.dup_key), { file: r.file_name });
}
const safe = s => String(s || 'unknown').replace(/[^A-Za-z0-9]+/g, '_').replace(/^_|_$/g, '');
const out = [];
for (let i = 0; i < parsed.length; i++) {
  const p = parsed[i];
  const j = p.json;
  const mid = (split[i] && split[i].json && split[i].json.gmail_message_id) || '';
  const flags = j.flags ? String(j.flags).split(';').filter(Boolean) : [];
  let status = j.status, dup_of = '', ref = '', link = '', action = 'upload';
  const key = j.dup_key;
  if (complete(key) && !flags.includes('no_text_layer') && !flags.includes('unknown_layout')) {
    const me = { file: j.fileName, id: mid + '|' + j.fileName, link: '' };
    if (known.has(key)) { const k = known.get(key); status = 'duplicate'; dup_of = k.file; link = k.link; ref = k.id; action = 'skip'; }
    else if (byNum.has(sn(key))) { status = 'needs_review'; flags.push('conflict'); dup_of = byNum.get(sn(key)).file; known.set(key, me); }
    else { known.set(key, me); byNum.set(sn(key), { file: j.fileName }); }
  }
  const drive_name = (j.total === null || !j.issue_date) ? 'unparsed_' + j.fileName : j.issue_date + '_' + safe(j.supplier) + '_' + Number(j.total).toFixed(2) + '.pdf';
  out.push({ json: Object.assign({}, j, { gmail_message_id: mid, status, flags: flags.join(';'), dup_of, ref, drive_link: link, action, drive_name }), binary: p.binary });
}
return out;
