// Node "Parse output" (Code, run once for all items).
// Turns the model's reply into one flat record per document. The model never decides the status.
// MODEL must match the model set in the "OpenRouter model" node.
const MODEL = 'deepseek/deepseek-v4-flash';
// Only items with a text layer reach the model, so the paired item index refers to this subset (not to all of Check text).
const src = $('Check text').all().filter(x => x.json.has_text);

function str(v) { if (v === null || v === undefined) return null; const s = String(v).trim(); return s === '' ? null : s; }
function num(v) { if (v === null || v === undefined || v === '') return null; const n = Number(String(v).replace(/[\s,]/g, '')); return Number.isFinite(n) ? n : null; }
function isoDate(v) { const s = str(v); if (!s) return null; const m = s.match(/^(\d{4}-\d{2}-\d{2})/); return m ? m[1] : s; }

const out = [];
const items = $input.all();
for (let i = 0; i < items.length; i++) {
  const it = items[i];
  const pi = it.pairedItem;
  let idx = i;
  if (pi && typeof pi.item === 'number') idx = pi.item;
  else if (Array.isArray(pi) && pi[0] && typeof pi[0].item === 'number') idx = pi[0].item;
  const file_name = src[idx] ? src[idx].json.file_name : ((it.json && it.json.file_name) || ('unknown_' + i));
  const rec = { file_name, doc_type: null, doc_number: null, reference_number: null, shipper: null, consignee: null, origin: null,
    destination: null, pieces: null, gross_weight_kg: null, chargeable_weight_kg: null, issue_date: null, containers: [],
    condition: null, exception_note: null, parse_flags: [], llm_model: MODEL };
  let raw = String((it.json && (it.json.text !== undefined ? it.json.text : it.json.output)) || '').trim();
  raw = raw.replace(/^```(?:json)?\s*/i, '').replace(/\s*```$/, '');
  let o = null;
  try { o = JSON.parse(raw); } catch (e) {
    const a = raw.indexOf('{'), b = raw.lastIndexOf('}');
    if (a >= 0 && b > a) { try { o = JSON.parse(raw.slice(a, b + 1)); } catch (e2) { o = null; } }
  }
  if (!o || typeof o !== 'object' || Array.isArray(o)) { rec.parse_flags.push('invalid_llm_output'); out.push({ json: rec }); continue; }
  const t = str(o.doc_type) ? String(o.doc_type).toLowerCase() : null;
  rec.doc_type = ['bol', 'awb', 'pod', 'unknown'].includes(t) ? t : null;
  if (!rec.doc_type) rec.parse_flags.push('invalid_llm_output');
  if (rec.doc_type === 'bol') {
    rec.doc_number = str(o.bl_number); rec.shipper = str(o.shipper); rec.consignee = str(o.consignee);
    rec.origin = str(o.port_of_loading); rec.destination = str(o.port_of_discharge);
    rec.pieces = num(o.packages); rec.gross_weight_kg = num(o.gross_weight_kg); rec.issue_date = isoDate(o.issue_date);
    rec.containers = Array.isArray(o.container_numbers) ? o.container_numbers.map(str).filter(Boolean) : [];
  } else if (rec.doc_type === 'awb') {
    rec.doc_number = str(o.awb_number); rec.shipper = str(o.shipper); rec.consignee = str(o.consignee);
    rec.origin = str(o.origin); rec.destination = str(o.destination);
    rec.pieces = num(o.pieces); rec.gross_weight_kg = num(o.gross_weight_kg); rec.chargeable_weight_kg = num(o.chargeable_weight_kg);
    rec.issue_date = isoDate(o.issue_date);
  } else if (rec.doc_type === 'pod') {
    rec.reference_number = str(o.reference_number); rec.consignee = str(o.receiver_name);
    rec.pieces = num(o.pieces_received); rec.issue_date = isoDate(o.delivered_at);
    const c = str(o.condition); rec.condition = c ? c.toLowerCase() : null; rec.exception_note = str(o.exception_note);
  }
  out.push({ json: rec });
}
return out;
