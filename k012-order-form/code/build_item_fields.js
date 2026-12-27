// Build item fields: JSON definition of the second form page (K012 v0.3).
// Items 1 to 5, each six dropdowns filled from the `lookups` tab plus a quantity; item 1 is required.
// An attribute without any value would give a required list nobody can fill in, so that is an error
// (error output: the "Form unavailable" page).
const ATTRS = ['item_type', 'size', 'color', 'material', 'finish', 'packaging'];

function buildItemFields(rows) {
  const lists = {};
  ATTRS.forEach((a) => {
    lists[a] = [];
    rows.forEach((r) => {
      const v = r[a] === undefined || r[a] === null ? '' : String(r[a]).trim();
      if (v !== '' && !lists[a].includes(v)) lists[a].push(v);
    });
  });
  const empty = ATTRS.filter((a) => lists[a].length === 0);
  if (empty.length) throw new Error('No values in the lookups tab for: ' + empty.join(', '));

  const fields = [];
  for (let n = 1; n <= 5; n++) {
    ATTRS.forEach((a) => {
      const f = { fieldLabel: 'Item ' + n + ' ' + a, fieldType: 'dropdown', fieldOptions: lists[a].map((v) => ({ option: v })) };
      if (n === 1) f.requiredField = true;
      fields.push(f);
    });
    const q = { fieldLabel: 'Item ' + n + ' qty', fieldType: 'number', placeholder: 'whole number' };
    if (n === 1) q.requiredField = true;
    fields.push(q);
  }
  return fields;
}

if (typeof $execution === 'undefined') {
  // loaded by node tests
  module.exports = { buildItemFields };
} else {
  const rows = $('Read lookups').all().map((i) => i.json);
  return [{ json: { fields: JSON.stringify(buildItemFields(rows)) } }];
}
