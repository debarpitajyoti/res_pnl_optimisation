// Restaurant spend optimizer: website logic (no build step).
const $ = (s) => document.querySelector(s);
const fmt = (x, d = 0) => (x === null || x === undefined || Number.isNaN(x)) ? '–'
  : Number(x).toLocaleString('en-IN', { maximumFractionDigits: d, minimumFractionDigits: d });
const rs = (x) => '₹' + fmt(x);
const charts = {};
let RESTAURANTS = [];

async function api(path, opts = {}) {
  const res = await fetch(path, opts);
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.detail || res.statusText);
  return body;
}
function toast(msg, err = false) {
  const el = document.createElement('div');
  el.className = 'toast' + (err ? ' err' : '');
  el.textContent = msg;
  $('#d-msg').appendChild(el);
  setTimeout(() => el.remove(), err ? 8000 : 4000);
}
function chart(id, config) {
  if (charts[id]) charts[id].destroy();
  charts[id] = new Chart(document.getElementById(id), config);
}

// ---------- tabs ----------
document.querySelectorAll('nav button').forEach((b) => b.addEventListener('click', () => {
  document.querySelectorAll('nav button').forEach((x) => x.classList.toggle('active', x === b));
  document.querySelectorAll('.tab').forEach((t) => t.classList.toggle('active', t.id === b.dataset.tab));
  if (b.dataset.tab === 'model') loadModel();
}));

// ---------- loading ----------
async function refreshAll() {
  const s = await api('/api/summary');
  $('#source').textContent = `${s.source} · ${s.date_from} to ${s.date_to}`;
  $('#d-summary').innerHTML = `<h3>Loaded data</h3>
    <b>${s.restaurants}</b> restaurants (<b>${s.clients}</b> ours) in <b>${s.groups}</b> competitor groups,
    ${s.platforms.join(' + ')}, ${s.date_from} to ${s.date_to}. ${fmt(s.rows)} rows.
    Owner ad log: ${fmt(s.ad_log_rows)} rows. Likely ad pushes spotted: ${s.likely_ad_pushes}.`;
  RESTAURANTS = await api('/api/restaurants');
  const opts = (onlyClients) => {
    const ours = RESTAURANTS.filter((r) => r.is_client);
    const rest = RESTAURANTS.filter((r) => !r.is_client);
    const o = (r) => `<option value="${r.restaurant_id}">${r.name} · ${r.locality} · ${r.cuisine}</option>`;
    return `<optgroup label="Our restaurants">${ours.map(o).join('')}</optgroup>` +
      (onlyClients ? '' : `<optgroup label="Competitors">${rest.map(o).join('')}</optgroup>`);
  };
  $('#p-rest').innerHTML = opts(false);
  $('#m-rest').innerHTML = opts(false);
  syncPlatforms();
  $('#p-out').classList.add('hidden');
  $('#m-out').classList.add('hidden');
}
function syncPlatforms() {
  const r = RESTAURANTS.find((x) => x.restaurant_id === $('#p-rest').value);
  $('#p-platforms').innerHTML = (r ? r.platforms : []).map((p) =>
    `<label><input type="checkbox" value="${p}" checked> ${p[0].toUpperCase() + p.slice(1)}</label>`).join('');
  const m = RESTAURANTS.find((x) => x.restaurant_id === $('#m-rest').value);
  $('#m-plat').innerHTML = (m ? m.platforms : []).map((p) => `<option>${p}</option>`).join('');
}
$('#p-rest').addEventListener('change', syncPlatforms);
$('#m-rest').addEventListener('change', syncPlatforms);

// ---------- planner ----------
$('#p-go').addEventListener('click', async () => {
  const platforms = [...document.querySelectorAll('#p-platforms input:checked')].map((x) => x.value);
  const body = {
    restaurant_id: $('#p-rest').value,
    budget: Number($('#p-budget').value || 0),
    mode: $('#p-mode').value,
    max_cost_per_order: $('#p-limit').value ? Number($('#p-limit').value) : null,
    platforms,
  };
  try { renderPlan(await api('/api/plan', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })); }
  catch (e) { toast(e.message, true); }
});

function renderPlan(p) {
  $('#p-out').classList.remove('hidden');
  const e = p.extra_orders;
  const name = RESTAURANTS.find((r) => r.restaurant_id === p.restaurant_id)?.name || p.restaurant_id;
  const base = p.baseline_orders_per_day;
  $('#p-headline').innerHTML = p.spent > 0
    ? `${name}: spend <b>${rs(p.spent)}</b> of ${rs(p.budget)} a day for about <b>${fmt(e.likely, 1)} extra orders a day</b>
       (range ${fmt(e.low, 1)}–${fmt(e.high, 1)}), <b>${rs(p.cost_per_extra_order)} per extra order</b>.
       ${p.kept > 0 ? `Keep ${rs(p.kept)}.` : ''}
       <div class="muted small">Today ≈ ${fmt(base.likely)} orders/day (range ${fmt(base.low)}–${fmt(base.high)}). Limit: ${rs(p.max_cost_per_order)} per extra order · ${p.mode} mode · typical order ${rs(p.aov)}.</div>`
    : `${name}: <b>keep the money.</b> No ad amount or offer level can buy an extra order for under ${rs(p.max_cost_per_order)} in ${p.mode} mode.
       <div class="muted small">Today ≈ ${fmt(base.likely)} orders/day. Try a higher limit or bold mode to see what it would take.</div>`;

  const rows = p.lines.filter((l) => l.spend > 0);
  $('#p-lines').innerHTML = `<tr><th>Option</th><th class="num">₹ / day</th><th class="num">Extra orders / day</th><th class="num">₹ per extra order</th><th class="num">Extra revenue after 30% commission, minus spend</th></tr>` +
    (rows.length ? rows.map((l) => {
      const what = l.lever === 'discount'
        ? `<div class="muted small">Offer ${rs(l.detail.suggested_rupees_off)} off (${fmt(l.detail.suggested_pct_of_order, 1)}% of order)${l.detail.current_rupees_off ? `, up from ${rs(l.detail.current_rupees_off)}` : ''}</div>` : '';
      return `<tr><td>${l.label}${what}</td><td class="num">${rs(l.spend)}</td>
        <td class="num">${fmt(l.extra_orders.likely, 1)} <span class="muted small">(${fmt(l.extra_orders.low, 1)}–${fmt(l.extra_orders.high, 1)})</span></td>
        <td class="num">${rs(l.cost_per_extra_order)}</td><td class="num">${rs(l.after_commission_minus_spend)}</td></tr>`;
    }).join('') : `<tr><td colspan="5" class="muted">Nothing worth funding at this limit.</td></tr>`);
  $('#p-stop').textContent = p.kept > 0 ? `Stopped because ${p.stop_reason}.` : '';

  $('#p-current').innerHTML = p.current_offers.map((c) => {
    if (!c.current_rupees_off) return `<p><b>${c.platform}</b>: no offer running.</p>`;
    const ok = c.cost_per_extra_order !== null && c.cost_per_extra_order <= p.max_cost_per_order;
    return `<p><b>${c.platform}</b>: ${rs(c.current_rupees_off)} off costs about ${rs(c.daily_cost)} a day and adds about
      ${fmt(c.orders_it_adds, 1)} orders a day: <span class="pill ${ok ? 'good' : 'bad'}">${rs(c.cost_per_extra_order)} per extra order</span>
      ${ok ? '' : '<br><span class="muted small">Above your limit: most of this discount goes to orders you would have got anyway. Consider a smaller offer.</span>'}</p>`;
  }).join('');

  const colors = ['#c2410c', '#2563eb', '#15803d', '#7c3aed'];
  chart('c-ads', {
    type: 'line',
    data: {
      labels: p.ads_curves[0]?.spend || [],
      datasets: p.ads_curves.flatMap((c, i) => [
        { label: c.label, data: c.likely, borderColor: colors[i], pointRadius: 0, tension: 0.2 },
        { label: c.label + ' (range)', data: c.high, borderColor: colors[i] + '33', backgroundColor: colors[i] + '18', pointRadius: 0, fill: '-1', borderWidth: 0 },
        { label: '_lo', data: c.low, borderColor: colors[i] + '33', backgroundColor: colors[i] + '18', pointRadius: 0, fill: '-2', borderWidth: 0 },
      ]),
    },
    options: { plugins: { legend: { labels: { filter: (it) => !it.text.startsWith('_') } } },
      scales: { x: { title: { display: true, text: '₹ per day on ads' }, ticks: { maxTicksLimit: 8 } }, y: { title: { display: true, text: 'extra orders / day' }, beginAtZero: true } } },
  });
  $('#p-ads-src').textContent = p.ads_curves.map((c) => `${c.label}: ${c.source}`).join(' · ');

  chart('c-disc', {
    type: 'scatter',
    data: {
      datasets: [
        ...p.discount_levels.map((d, i) => ({
          label: d.label, backgroundColor: colors[i], borderColor: colors[i],
          data: d.levels.filter((l) => l.cost_per_extra_order !== null).map((l) => ({ x: l.rupees_off, y: l.cost_per_extra_order })),
        })),
        { label: 'Your limit', type: 'line', borderDash: [6, 4], borderColor: '#6b6a66', pointRadius: 0,
          data: [{ x: 0, y: p.max_cost_per_order }, { x: Math.max(...p.discount_levels.flatMap((d) => d.levels.map((l) => l.rupees_off)), 50), y: p.max_cost_per_order }] },
      ],
    },
    options: { scales: { x: { title: { display: true, text: '₹ off per order' } }, y: { title: { display: true, text: '₹ per extra order' }, beginAtZero: true } } },
  });
}

// ---------- market view ----------
$('#m-go').addEventListener('click', async () => {
  try { renderMarket(await api(`/api/timeline/${$('#m-rest').value}/${$('#m-plat').value}`)); }
  catch (e) { toast(e.message, true); }
});
function renderMarket(t) {
  $('#m-out').classList.remove('hidden');
  const burstDays = new Set();
  t.bursts.forEach((b) => { for (let d = new Date(b.start); d <= new Date(b.end); d.setDate(d.getDate() + 1)) burstDays.add(d.toISOString().slice(0, 10)); });
  const maxO = Math.max(...t.orders_high.filter((x) => x !== null));
  const adMap = Object.fromEntries(t.ad_log.map((a) => [a.date, a.spend]));
  chart('c-orders', {
    data: {
      labels: t.dates,
      datasets: [
        { type: 'line', label: 'Estimated orders (likely)', data: t.orders_likely, borderColor: '#c2410c', pointRadius: 0, yAxisID: 'y' },
        { type: 'line', label: 'High', data: t.orders_high, borderColor: '#c2410c22', backgroundColor: '#c2410c14', fill: '-1', pointRadius: 0, yAxisID: 'y' },
        { type: 'line', label: 'Low', data: t.orders_low, borderColor: '#c2410c22', backgroundColor: '#c2410c14', fill: '-2', pointRadius: 0, yAxisID: 'y' },
        { type: 'bar', label: 'Likely ad push', data: t.dates.map((d) => burstDays.has(d) ? maxO : null), backgroundColor: '#7c3aed22', yAxisID: 'y', barPercentage: 1, categoryPercentage: 1 },
        { type: 'line', label: '₹ off per order', data: t.rupees_off, borderColor: '#2563eb', stepped: true, pointRadius: 0, yAxisID: 'y2' },
        { type: 'bar', label: 'Owner ad spend (₹)', data: t.dates.map((d) => adMap[d] ?? null), backgroundColor: '#f59e0b', yAxisID: 'y3' },
      ],
    },
    options: { interaction: { mode: 'index', intersect: false },
      scales: { x: { ticks: { maxTicksLimit: 12 } }, y: { beginAtZero: true, title: { display: true, text: 'orders / day' } },
        y2: { position: 'right', beginAtZero: true, grid: { display: false }, title: { display: true, text: '₹ off per order' } },
        y3: { display: false, beginAtZero: true } } },
  });
  chart('c-share', {
    type: 'line',
    data: { labels: t.dates, datasets: [{ label: 'Slice of group orders (%)', data: t.share.map((x) => x === null ? null : x * 100), borderColor: '#15803d', pointRadius: 0 }] },
    options: { scales: { x: { ticks: { maxTicksLimit: 8 } }, y: { beginAtZero: true } } },
  });
  $('#m-cohort').textContent = t.cohort.replaceAll('|', ' · ');
  $('#m-rivals').innerHTML = `<tr><th>Restaurant</th><th class="num">Avg slice</th><th class="num">Avg offer depth</th><th class="num">Rating</th></tr>` +
    t.rivals.map((r) => `<tr class="${r.is_self ? 'self' : ''}"><td>${r.name}</td><td class="num">${fmt(r.share * 100, 1)}%</td>
      <td class="num">${fmt(r.avg_depth * 100, 0)}%</td><td class="num">${fmt(r.rating, 1)}</td></tr>`).join('');
}

// ---------- model ----------
const PLAIN = {
  pull_rel: (b) => `Going from no offer to about 20% off makes the slice about ${fmt((Math.exp(b * 0.632) - 1) * 100)}% bigger (others unchanged).`,
  rating_rel: (b) => `+0.1 stars vs competitors ≈ ${fmt((Math.exp(b * 0.1) - 1) * 100, 1)}% bigger slice.`,
  eta_rel: (b) => `5 minutes slower than competitors ≈ ${fmt((Math.exp(b * 5) - 1) * 100, 1)}% change in slice.`,
  momentum: (b) => `About ${fmt(b * 100)}% of a good or bad week carries into the next.`,
};
async function loadModel() {
  try {
    const m = await api('/api/model');
    $('#mo-factors').innerHTML = `<tr><th>Factor</th><th>In plain words</th><th class="num">Effect ± uncertainty</th></tr>` +
      m.factors.map((f) => `<tr><td>${f.factor}${f.from_prior ? ' <span class="pill">assumed</span>' : ''}</td><td>${PLAIN[f.key](f.effect)}</td>
        <td class="num">${fmt(f.effect, 3)} ± ${fmt(f.uncertainty, 3)}</td></tr>`).join('');
    $('#mo-fit').textContent = `Learned from ${fmt(m.rows_used)} restaurant-days. "Assumed" = the data never varied this factor, so a starting guess is used.`;
    const cal = Object.entries(m.ad_calibration);
    $('#mo-ads').innerHTML = `<p>Ads aren't scraped. The model treats a sudden rise in a restaurant's slice that rating, offers and demand don't explain as a likely ad push.</p>
      <p><b>Typical jump size by group:</b><br>${Object.entries(m.typical_ad_lift).filter(([k]) => k !== '_all').map(([k, v]) => `${k.replaceAll('|', ' · ')}: +${fmt(v * 100)}%`).join('<br>') || 'none spotted yet'}<br><span class="muted small">Jumps are picked for being unusually high, so they overstate a typical push. The planner caps an ad ceiling at +80% of today's orders.</span></p>
      <p><b>Extra orders per ₹ from owner ad logs:</b><br>${cal.length ? cal.map(([p, c]) => `${p}: ${fmt(c.orders_per_rupee * 100, 2)} per ₹100 (from ${c.ad_days} ad days)`).join('<br>') : 'No ad log yet: using the industry prior (₹5–15 per click).'}</p>`;
    $('#mo-bursts').innerHTML = `<tr><th>Restaurant</th><th>Platform</th><th>From</th><th>To</th><th class="num">Days</th><th class="num">Jump</th></tr>` +
      m.likely_ad_pushes.map((b) => `<tr><td>${b.restaurant_name}</td><td>${b.platform}</td><td>${b.start}</td><td>${b.end}</td><td class="num">${b.days}</td><td class="num">+${fmt(b.lift * 100)}%</td></tr>`).join('');
    $('#mo-assume').textContent = JSON.stringify(m.assumptions, null, 2);
  } catch (e) { toast(e.message, true); }
}

// ---------- data ----------
async function afterLoad(p) {
  try { await p; toast('Data loaded and model rebuilt.'); await refreshAll(); } catch (e) { toast(e.message, true); }
}
$('#d-upload').addEventListener('click', () => {
  const f = $('#d-scrape').files[0];
  if (!f) return toast('Choose a scrape CSV first.', true);
  const fd = new FormData();
  fd.append('scrape', f);
  if ($('#d-ads').files[0]) fd.append('ads', $('#d-ads').files[0]);
  afterLoad(api('/api/data/upload', { method: 'POST', body: fd }));
});
$('#d-paste').addEventListener('click', () => {
  const scrape_csv = $('#d-paste-scrape').value;
  if (!scrape_csv.trim()) return toast('Paste the scrape CSV first.', true);
  afterLoad(api('/api/data/paste', { method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ scrape_csv, ads_csv: $('#d-paste-ads').value || null }) }));
});
$('#d-dummy').addEventListener('click', () => afterLoad(api(`/api/data/dummy?seed=${$('#d-seed').value}&days=${$('#d-days').value}`, { method: 'POST' })));

(async function init() {
  const cols = await api('/api/columns');
  const tbl = (title, c) => `<tr><th>${title}</th><th>Meaning</th></tr>` + Object.entries(c).map(([k, v]) => `<tr><td><code>${k}</code></td><td>${v}</td></tr>`).join('');
  $('#d-cols-scrape').innerHTML = tbl('Scrape CSV column', cols.scrape);
  $('#d-cols-ads').innerHTML = tbl('Ad log CSV column (optional)', cols.ads);
  try { await refreshAll(); } catch (e) {
    toast('No data loaded yet. Go to Data to upload or generate some.', true);
  }
})();
