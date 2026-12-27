// Build template data: replaceAllText requests for the Docs production order template (K012 v0.3).
// Table row n holds item n of the form, so the row number equals line_no in the order_lines tab.
const ATTRS = ['item_type', 'size', 'color', 'material', 'finish', 'packaging'];

function buildTemplateData(o) {
  const rep = (key, value) => ({
    replaceAllText: {
      containsText: { text: '{{' + key + '}}', matchCase: true },
      replaceText: value === undefined || value === null ? '' : String(value),
    },
  });
  const requests = [
    rep('order_id', o.order_id),
    rep('customer', o.customer),
    rep('delivery_date', o.delivery_date),
    rep('note', o.note),
  ];
  for (let n = 1; n <= 5; n++) {
    const l = o.lines.find((x) => x.line_no === n);
    ATTRS.forEach((a, i) => requests.push(rep('l' + n + '_a' + (i + 1), l ? l[a] : '')));
    requests.push(rep('l' + n + '_qty', l ? l.qty : ''));
  }
  return { requests, file_name: 'PO-' + o.order_id };
}

if (typeof $execution === 'undefined') {
  // loaded by node tests
  module.exports = { buildTemplateData };
} else {
  return [{ json: buildTemplateData($('Check duplicate').first().json) }];
}
