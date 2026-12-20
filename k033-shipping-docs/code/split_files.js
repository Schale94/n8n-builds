// Node "Split files" (Code, run once for all items).
// One item per uploaded PDF (form trigger puts every file into its own binary property).
// Items are sorted by file name so the first copy of a document is always the same one (duplicates are decided by order).
const out = [];
for (const item of $input.all()) {
  for (const key of Object.keys(item.binary || {})) {
    const b = item.binary[key];
    const name = String(b.fileName || key);
    if (!(String(b.mimeType || '') === 'application/pdf' || /\.pdf$/i.test(name))) continue;
    out.push({ json: { file_name: name }, binary: { data: b } });
  }
}
if (!out.length) throw new Error('No PDF files in submission');
out.sort((a, b) => a.json.file_name.localeCompare(b.json.file_name));
return out;
