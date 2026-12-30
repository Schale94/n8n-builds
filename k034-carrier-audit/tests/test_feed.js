// Test runner only: rebuilds the files from data/ so the workflow can run without an upload.
const scenario = $input.first().json.scenario;
const trk = (n) => '1ZSAMPLE' + String(n).padStart(10, '0');
const F = ['FRT', '003', 'Ground'], U = ['FSC', 'FSC', 'Fuel Surcharge'], R = ['ACC', 'RES', 'Residential Surcharge'], D = ['ACC', 'ADC', 'Address Correction'], V = ['MSC', 'SVC', 'Service Fee'];
let ships = [], charges = [];
const ship = (n, cost = '10.00', client = ['Client A (SAMPLE)', 'Client B (SAMPLE)', 'Client C (SAMPLE)'][n % 3]) =>
  ships.push(['S-' + String(ships.length + 1).padStart(3, '0'), trk(n), client, '2026-12-14', cost]);
const charge = (t, amount, kind = F, cat = 'SHP', lead = '') => charges.push([typeof t === 'number' ? trk(t) : t, amount, kind, cat, lead]);
let number, date, total, width = 270;
if (['A', 'E'].includes(scenario)) {
  number = '0000034001'; date = '2026-12-19'; total = '412.51';
  for (let n = 1; n <= 27; n++) {
    ship(n);
    if (n <= 8) { charge(n, '8.50'); charge(n, '1.50', U); }
    else if (n === 11) { charge(n, '5.00', F, 'SHP', trk(n)); charge(911, '5.00', F, 'SHP', trk(n)); }
    else charge(n, n === 9 ? '10.50' : n === 10 ? '9.50' : '10.00');
  }
  ship(101); charge(101, '10.51'); ship(102); charge(102, '5.00');
  ship(103); charge(103, '6.00'); charge(103, '4.00', R); ship(104); charge(104, '10.00'); charge(104, '4.00', R);
  ship(105); charge(105, '10.00'); charge(105, '10.00'); charge(106, '10.00'); charge('', '3.00', V, 'MIS');
  ship(108); charge(108, scenario === 'E' ? 'abc' : '10.00'); ship(109); charge(109, '14.10'); charge(109, '-     4.10');
  ship(110); ship(110); charge(110, '10.00'); ship(111, ''); charge(111, '10.00'); ship(112);
  ship(113, '10.00', '=1+1'); charge(113, '10.00'); ship(114); charge('7.94E+11', '10.00'); ship(115); charge(115, '9.80'); charge(115, '0.20', F, 'ADJ');
} else {
  number = '0000034002'; date = '2026-12-26'; total = '56.00';
  for (const n of [201, 202, 203, 112, 13]) { ship(n); charge(n, '10.00'); }
  ship(12); charge(12, '6.00', D);
  if (scenario !== 'B') { number = '0000034003'; total = '31.00'; charges = charges.slice(0, 3); }
  if (scenario === 'D') width = 250;
}
const csv = (rows) => rows.map((r) => r.join(',')).join('\r\n') + '\r\n';
const invoice = csv(charges.map(([t, amount, kind, cat, lead]) => {
  const r = Array(270).fill('');
  [[1, '2.1'], [5, date], [6, number], [11, total], [14, lead], [21, t], [35, cat], [44, kind[0]], [45, kind[1]], [46, kind[2]], [53, amount]].forEach(([c, v]) => { r[c - 1] = v; });
  return r.slice(0, width);
}));
const shipments = csv([['shipment_id', 'tracking_number', 'client', 'ship_date', 'expected_cost'], ...ships]);
const [one, two] = scenario === 'swapped' ? [invoice, shipments] : [shipments, invoice];
const file = (data, name) => this.helpers.prepareBinaryData(Buffer.from(data), name, 'text/csv');
return [{ json: { scenario }, binary: { shipments: await file(one, 'shipments.csv'), carrier_invoice: await file(two, 'invoice.csv') } }];
