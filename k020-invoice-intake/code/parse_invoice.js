// Node "Parse invoice" (Code, run once for each item). Deterministic parser, no LLM.
// Input: $json.text (text layer of the PDF) and $json.fileName. Output: one flat item, binary passed through.
function parseInvoice(text, fileName, nowMs) {
  const flags = [];
  const out = { fileName: fileName, supplier: '', invoice_number: '', issue_date: '', net: null, vat: null, total: null, currency: '', status: 'ok', flags: '', dup_key: '' };
  const raw = typeof text === 'string' ? text : '';
  if (raw.trim().length < 20) { out.status = 'needs_review'; out.flags = 'no_text_layer'; return out; }
  const lines = raw.split(/\r?\n/).map(s => s.trim()).filter(Boolean);
  out.supplier = lines[0] || '';
  const parseAmount = (s) => {
    let t = String(s).replace(/[^\d.,]/g, '');
    if (!t) return null;
    const c = t.lastIndexOf(','), d = t.lastIndexOf('.');
    if (c >= 0 && d >= 0) t = c > d ? t.replace(/\./g, '').replace(',', '.') : t.replace(/,/g, '');
    else if (c >= 0) t = /^\d{1,3}(,\d{3})+$/.test(t) ? t.replace(/,/g, '') : t.replace(',', '.');
    else if (d >= 0) t = /^\d{1,3}(\.\d{3})+$/.test(t) ? t.replace(/\./g, '') : t;
    const n = Number(t);
    return Number.isFinite(n) ? Math.round(n * 100) / 100 : null;
  };
  const parseDate = (s) => {
    let y, mo, d;
    let m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s);
    if (m) { y = +m[1]; mo = +m[2]; d = +m[3]; }
    else {
      m = /^(\d{1,2})\.(\d{1,2})\.(\d{4})\.?$/.exec(s);
      if (!m) return null;
      y = +m[3]; mo = +m[2]; d = +m[1];
    }
    const dt = new Date(Date.UTC(y, mo - 1, d));
    if (dt.getUTCFullYear() !== y || dt.getUTCMonth() !== mo - 1 || dt.getUTCDate() !== d) return null;
    return String(y) + '-' + String(mo).padStart(2, '0') + '-' + String(d).padStart(2, '0');
  };
  const find = (rules, conv, name) => {
    for (const re of rules) {
      const vals = [];
      for (const ln of lines) { const m = re.exec(ln); if (m) { const v = conv(m[1]); if (v !== null && v !== '') vals.push(v); } }
      if (vals.length) { if (new Set(vals).size > 1) flags.push('ambiguous_field:' + name); return vals[0]; }
    }
    return null;
  };
  const AMT = '([\\d][\\d.,]*)';
  const num = find([/^(?:RAČUN|Račun)\s*br(?:\.|\b)\s*:?\s*([A-Za-z0-9][A-Za-z0-9\-\/]*)/i, /^Broj dokumenta\s*:?\s*([A-Za-z0-9][A-Za-z0-9\-\/]*)/i, /^Invoice\s*(?:No\.?|Number|#)\s*:?\s*([A-Za-z0-9][A-Za-z0-9\-\/]*)/i], v => v, 'invoice_number');
  const dateRaw = find([/^(?:Datum izdavanja|Issue date)\s*:?\s*(\S+)/i, /^(?:Datum|Date)\s*:\s*(\S+)/i], v => v, 'issue_date');
  const net = find([new RegExp('^(?:Osnovica|Ukupno bez PDV-a|Subtotal|Net amount)\\s*:?\\s*' + AMT, 'i')], parseAmount, 'net');
  const vat = find([new RegExp('^(?:PDV|VAT)(?:\\s*\\(?\\d+(?:[.,]\\d+)?\\s*%\\)?)?\\s*:?\\s*' + AMT, 'i')], parseAmount, 'vat');
  const total = find([new RegExp('^(?:Ukupno za platiti|Total due|Ukupno s PDV-om|Total)\\s*:?\\s*' + AMT, 'i')], parseAmount, 'total');
  const totalLine = lines.find(l => /^(?:Ukupno za platiti|Total due|Ukupno s PDV-om|Total)/i.test(l)) || '';
  const cm = /\b(EUR|USD|GBP)\b/.exec(totalLine) || /\b(EUR|USD|GBP)\b/.exec(raw);
  const currency = cm ? cm[1] : (/€/.test(totalLine) ? 'EUR' : '');
  const issue = dateRaw ? parseDate(dateRaw) : null;
  if (dateRaw && !issue) flags.push('ambiguous_field:issue_date');
  out.invoice_number = num || ''; out.issue_date = issue || ''; out.net = net; out.vat = vat; out.total = total; out.currency = currency;
  const missing = [];
  if (!out.invoice_number) missing.push('invoice_number');
  if (!dateRaw) missing.push('issue_date');
  if (net === null) missing.push('net');
  if (vat === null) missing.push('vat');
  if (total === null) missing.push('total');
  if (!currency) missing.push('currency');
  if (missing.length >= 4) flags.push('unknown_layout');
  else if (missing.length) flags.push('missing_field:' + missing.join(','));
  if (net !== null && vat !== null && total !== null && Math.abs(net + vat - total) > 0.05) flags.push('sum_mismatch');
  if (issue) {
    const t = Date.parse(issue + 'T00:00:00Z');
    if (t > nowMs + 86400000 || t < nowMs - 400 * 86400000) flags.push('date_out_of_range');
  }
  out.flags = flags.join(';');
  out.status = flags.length ? 'needs_review' : 'ok';
  const norm = s => String(s).toLowerCase().replace(/đ/g, 'dj').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9]/g, '');
  out.dup_key = [norm(out.supplier), norm(out.invoice_number), total === null ? '' : total.toFixed(2)].join('|');
  return out;
}
return { json: parseInvoice($json.text, $json.fileName, Date.now()), binary: $input.item.binary };
