// Node "Check text" (Code, run once for all items).
// Re-attaches the file name (Extract From File keeps the source json; paired item is the fallback) and decides whether the PDF has a usable text layer.
const src = $('Split files').all();
const out = [];
const items = $input.all();
for (let i = 0; i < items.length; i++) {
  const it = items[i];
  const pi = it.pairedItem;
  let idx = i;
  if (pi && typeof pi.item === 'number') idx = pi.item;
  else if (Array.isArray(pi) && pi[0] && typeof pi[0].item === 'number') idx = pi[0].item;
  const file_name = (it.json && it.json.file_name) || (src[idx] ? src[idx].json.file_name : ('unknown_' + i));
  const raw = String((it.json && it.json.text) || '');
  const has_text = raw.replace(/\s/g, '').length >= 20;
  out.push({ json: { file_name, has_text, text: raw.slice(0, 12000) } });
}
return out;
