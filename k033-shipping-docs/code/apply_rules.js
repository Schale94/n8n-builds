// Node "Apply rules" (Code, run once for all items).
// Input: rows read from the Sheet (may be empty). Parsed documents come from "Parse output".
// The model reads, these rules decide: status is "ok" only when no rule raised a flag.
function safe(fn, fallback) { try { return fn(); } catch (e) { return fallback; } }
const parsed = safe(() => $('Parse output').all().map(i => i.json), []);
const sheet = $input.all().map(i => i.json).filter(r => r && String(r.file_name || '').trim() !== '' && String(r.status || '') !== 'error');
const now = safe(() => $now.toFormat('yyyy-MM-dd HH:mm:ss'), new Date().toISOString().slice(0, 19).replace('T', ' '));

// ---- check digits ----
const LV = (() => { let v = 10; const m = {}; for (const ch of 'ABCDEFGHIJKLMNOPQRSTUVWXYZ') { if (v % 11 === 0) v++; m[ch] = v++; } return m; })();
function containerStatus(raw) {                       // ISO 6346: 3 owner letters, category U/J/Z, 6 digits, check digit
  const s = String(raw).toUpperCase().replace(/[^A-Z0-9]/g, '');
  if (!/^[A-Z]{3}[UJZ]\d{7}$/.test(s)) return 'container_format';
  let sum = 0;
  for (let i = 0; i < 10; i++) sum += (/[A-Z]/.test(s[i]) ? LV[s[i]] : Number(s[i])) * Math.pow(2, i);
  return ((sum % 11) % 10) === Number(s[10]) ? null : 'container_check_digit';
}
function awbDigits(raw) { return String(raw).replace(/[^0-9]/g, ''); }
function awbStatus(raw) {                             // 3 prefix digits + 7 serial digits + check digit = serial mod 7
  const d = awbDigits(raw);
  if (!/^\d{11}$/.test(d)) return 'awb_format';
  return (Number(d.slice(3, 10)) % 7) === Number(d[10]) ? null : 'awb_check_digit';
}
function validDate(s) {                               // real calendar date, not in the future
  if (!/^\d{4}-\d{2}-\d{2}$/.test(s)) return 'invalid_date';
  const d = new Date(s + 'T00:00:00Z');
  if (isNaN(d.getTime()) || d.toISOString().slice(0, 10) !== s) return 'invalid_date';
  return d.getTime() > Date.now() + 24 * 3600 * 1000 ? 'future_date' : null;
}
const key = s => String(s || '').toUpperCase().replace(/[^A-Z0-9]/g, '');
function docKey(type, number, ref) { return type === 'pod' ? key(ref) : (type === 'awb' ? awbDigits(number) : key(number)); }

// ---- known documents (Sheet first, then this batch) ----
const known = sheet.map(r => ({ type: String(r.doc_type), number: r.doc_number, file: r.file_name, pieces: Number(r.pieces), status: r.status }));
const seen = new Map();   // dedupe key -> first file name
const lookup = new Map(); // link key -> pieces
for (const r of known) {
  const k = docKey(r.type, r.number, r.number);
  if (k && !seen.has(r.type + '|' + k)) seen.set(r.type + '|' + k, r.file);
  // PODs in the Sheet store the reference in reference_number; dedupe them by that
}
for (const r of sheet) if (String(r.doc_type) === 'pod') { const k = docKey('pod', '', r.reference_number); if (k && !seen.has('pod|' + k)) seen.set('pod|' + k, r.file_name); }
for (const r of known) if ((r.type === 'bol' || r.type === 'awb') && r.number) lookup.set(r.type === 'awb' ? awbDigits(r.number) : key(r.number), r.pieces);
for (const p of parsed) if ((p.doc_type === 'bol' || p.doc_type === 'awb') && p.doc_number) {
  const k = p.doc_type === 'awb' ? awbDigits(p.doc_number) : key(p.doc_number);
  if (!lookup.has(k)) lookup.set(k, p.pieces);
}

const REQ = {
  bol: ['doc_number', 'shipper', 'consignee', 'origin', 'destination', 'pieces', 'gross_weight_kg', 'issue_date'],
  awb: ['doc_number', 'shipper', 'consignee', 'origin', 'destination', 'pieces', 'gross_weight_kg', 'issue_date'],
  pod: ['reference_number', 'issue_date', 'pieces'],
};
const out = [];
for (const p of parsed) {
  const flags = [].concat(p.parse_flags || []);
  let dup_of = '';
  const t = p.doc_type;
  if (t === 'unknown') flags.push('unknown_doc_type');
  if (REQ[t]) {
    for (const f of REQ[t]) if (p[f] === null || p[f] === undefined || p[f] === '') flags.push('missing_' + f);
    if (p.issue_date) { const e = validDate(p.issue_date); if (e) flags.push(e); }
    if (t === 'bol') {
      for (const c of p.containers || []) { const e = containerStatus(c); if (e && !flags.includes(e)) flags.push(e); }
      for (const f of ['origin', 'destination']) if (p[f] && !/^[A-Z]{2}[A-Z0-9]{3}$/.test(String(p[f]).toUpperCase())) { if (!flags.includes('invalid_locode')) flags.push('invalid_locode'); }
      if (p.gross_weight_kg !== null && !(p.gross_weight_kg > 0)) flags.push('invalid_weight');
      if (p.pieces !== null && !(p.pieces > 0)) flags.push('invalid_pieces');
    }
    if (t === 'awb') {
      if (p.doc_number) { const e = awbStatus(p.doc_number); if (e) flags.push(e); }
      for (const f of ['origin', 'destination']) if (p[f] && !/^[A-Z]{3}$/.test(String(p[f]).toUpperCase())) { if (!flags.includes('invalid_iata')) flags.push('invalid_iata'); }
      if (p.gross_weight_kg !== null && !(p.gross_weight_kg > 0)) flags.push('invalid_weight');
      if (p.chargeable_weight_kg !== null && p.gross_weight_kg !== null && p.chargeable_weight_kg < p.gross_weight_kg) flags.push('chargeable_lt_gross');
      if (p.pieces !== null && !(p.pieces > 0)) flags.push('invalid_pieces');
    }
    if (t === 'pod') {
      const k = key(p.reference_number), kd = awbDigits(p.reference_number);
      if (p.reference_number) {
        const linked = lookup.has(k) ? lookup.get(k) : (kd.length === 11 && lookup.has(kd) ? lookup.get(kd) : undefined);
        if (linked === undefined) flags.push('orphan_pod');
        else if (p.pieces !== null && Number.isFinite(linked) && p.pieces !== linked) flags.push('pieces_mismatch');
      }
      if (p.condition === 'exception') flags.push('condition_exception');
      else if (p.condition !== 'clean') flags.push('invalid_condition');
    }
    // duplicate: same doc_type + document number (POD: reference number); first copy wins
    const dk = docKey(t, p.doc_number, p.reference_number);
    if (dk) {
      const hit = seen.get(t + '|' + dk);
      if (hit) dup_of = hit; else seen.set(t + '|' + dk, p.file_name);
    }
  }
  let status = flags.length ? 'needs_review' : 'ok';
  if (dup_of) status = 'duplicate';
  out.push({ json: {
    processed_at: now, file_name: p.file_name, doc_type: t || '', doc_number: p.doc_number || '', reference_number: p.reference_number || '',
    shipper: p.shipper || '', consignee: p.consignee || '', origin: p.origin || '', destination: p.destination || '',
    pieces: p.pieces === null ? '' : p.pieces, gross_weight_kg: p.gross_weight_kg === null ? '' : p.gross_weight_kg,
    issue_date: p.issue_date || '', status, flags: flags.join(', '), dup_of, llm_model: p.llm_model || '',
  } });
}
return out;
