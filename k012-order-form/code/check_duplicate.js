// Check duplicate: source of truth for the "Check duplicate" Code node (K012 v0.3).
// Same email and same items (items_hash) within the window => possible_duplicate.
// Input: the validated order and the rows of the `orders` tab; null means the tab could not be read,
// and then the order goes to a person instead of being lost or passed unchecked.

const DUP_WINDOW_MIN = 10;

function str(v) {
  return v === undefined || v === null ? '' : String(v).trim();
}

function checkDuplicate(order, recent, now, windowMin) {
  const out = Object.assign({}, order);
  const addFlag = (name) => {
    const flags = str(out.flags) === '' ? [] : str(out.flags).split(';');
    flags.push(name);
    out.flags = [...new Set(flags)].sort().join(';');
    out.status = 'needs_review';
  };
  if (recent === null) {
    addFlag('duplicate_check_failed');
    return out;
  }
  if (!order.items_hash) return out;
  const windowMs = windowMin * 60 * 1000;
  const email = str(order.email).toLowerCase();
  const dup = (recent || []).some((r) => {
    const t = Date.parse(str(r.submitted_at));
    return (
      str(r.email).toLowerCase() === email &&
      str(r.items_hash) === str(order.items_hash) &&
      !Number.isNaN(t) &&
      now.getTime() - t >= 0 &&
      now.getTime() - t <= windowMs
    );
  });
  if (dup) addFlag('possible_duplicate');
  return out;
}

// Every row the Sheets node reads has a row_number. An empty tab gives one empty item.
// Anything else (the node failed and passed its input or an error on) is not a read.
function readRows(items) {
  const rows = items.filter((r) => r && Object.keys(r).length > 0);
  return rows.every((r) => r.row_number !== undefined) ? rows : null;
}

if (typeof $execution === 'undefined') {
  // loaded by node tests
  module.exports = { checkDuplicate, readRows };
} else {
  const order = $('Validate order').first().json;
  let recent = null;
  try {
    recent = readRows($('Read recent orders').all().map((i) => i.json));
  } catch (e) {
    recent = null;
  }
  return [{ json: checkDuplicate(order, recent, new Date(), DUP_WINDOW_MIN) }];
}
