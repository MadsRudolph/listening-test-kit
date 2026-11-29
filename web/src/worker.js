// Listening-test kit server (Cloudflare Worker): stores questionnaire answers in KV and shows the results.
// Everything about the test itself (parts, hidden conditions, sample orders, questions, seats) comes from
// ./plan.js, which `python3 -m kit build <test.json> -o web/src/plan.js` writes from the test definition.
//
//   POST /api/submit                 one listener's answers (from public/index.html)
// Group sessions: the listeners in the room share one sample order per blind part, picked by the SESSION:
// order row = ((session - 1) mod rows) + 1. A listener is identified as <session><seat>, e.g. 3M.
//   GET  /results?key=ADMIN_KEY      summary page (means per condition, consistency check)
//   GET  /results.csv?key=ADMIN_KEY  long-format CSV, one row per answer, hidden conditions filled in
// Solo rounds (optional; only for parts that automation can set, e.g. levels on a MiniDSP over USB): one
// listener alone in the room drives the control panel on the PC from the phone, through SoloRoom below.
//   POST /api/solo/new?key=…   panel: start a round (random sample orders, 4-digit code). Seat 'S', listener '<n>S'
//   POST /api/solo/panel?key=… panel: report its state, get the round (with the orders) and the phone's command
//   POST /api/solo/end?key=…   panel: end the round
//   GET  /api/solo/phone?code= phone: the round's plan and the panel's state (never the orders)
//   POST /api/solo/cmd          phone: {code, action: play|stop, item: <part><k> | T<k>}
//                               tune page (/tune.html): {code, action: gain, out1, out2}  |  {code, action: pick, out1, out2, track, note}
// "gain" sets the automated levels by hand (within their ranges, 0.1 dB steps); the panel reports a gain to the
// phone only when it was set by hand or is the design, never after a blind sample.
import PLAN from './plan.js';

const PARTS = PLAN.parts.filter(p => p.enabled);
const RATE = PARTS.filter(p => p.kind === 'rate');
const BLIND = PARTS.filter(p => p.kind === 'blind');
const RATED = PARTS.filter(p => p.questions.length);                     // parts that ask anything
const SOLO_BLIND = BLIND.filter(p => p.solo === true);
const SEATS = PLAN.sessions.seats.map(s => s.id);
const Q = PLAN.questions;
const rangeOf = q => { const v = Q[q].scale.values; return [Math.min(...v), Math.max(...v)]; };
const itemsOf = p => (p.kind === 'rate' ? p.items.map(i => i.id) : p.sample_ids);
const orderRow = (p, n) => ((n - 1) % p.orders.length) + 1;

// Tune-by-ear: the levels at MiniDSP outputs 0 and 1 (Out 1 / Out 2), if the test automates them.
const MINIDSP = ((PLAN.automation || {}).minidsp_2x4hd || {}).outputs || {};
const OUT_SETTING = { out1: Object.keys(MINIDSP).find(k => MINIDSP[k] === 0), out2: Object.keys(MINIDSP).find(k => MINIDSP[k] === 1) };
const TUNE = !!(OUT_SETTING.out1 && OUT_SETTING.out2);
const GAIN_RANGE = TUNE ? { out1: PLAN.settings[OUT_SETTING.out1].range, out2: PLAN.settings[OUT_SETTING.out2].range } : null;

// What the phone form and the tune page may know: the questions and the shape of each part, never the orders,
// the conditions or the settings behind them (listeners must not learn what a blind part varies).
export const PUBLIC_PLAN = {
  // only an anonymous id (for the phone's saved draft): the title could tell listeners what is being varied
  test: { id: [...PLAN.test.title].reduce((h, c) => (Math.imul(h, 31) + c.charCodeAt(0)) >>> 0, 7).toString(36) },
  sessions: { seats: PLAN.sessions.seats.map(({ id, label }) => ({ id, label })), solo: !!(PLAN.sessions.solo && SOLO_BLIND.length) },
  tracks: PLAN.tracks.map(({ id, name, about, length }) => ({ id, name, about, length })),
  gap: PLAN.sessions.gap_seconds || 0,
  rating_seconds: PLAN.sessions.rating_seconds || 0,
  questions: PLAN.questions,
  listener_questions: PLAN.listener_questions,
  closing_questions: PLAN.closing_questions,
  parts: PARTS.filter(p => p.questions.length).map(p => ({
    id: p.id, kind: p.kind, intro: p.intro, questions: p.questions, optional: p.optional, solo: p.solo, run_key: p.run_key,
    ...(p.kind === 'rate' ? { items: p.items.map(({ id, track }) => ({ id, track })), note_key: p.note_key }
      : { samples: p.sample_ids.length, sample_ids: p.sample_ids, play: p.play, comment: p.comment, final: p.final,
          final_key: p.final_key, final_values: p.final_values }),
  })),
  tune: TUNE ? Object.fromEntries(['out1', 'out2'].map(o => {
    const k = OUT_SETTING[o], st = PLAN.settings[k];
    return [o, { label: st.label, hint: st.hint || '', range: st.range, design: PLAN.design[k] }];
  })) : null,
};

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    if (url.pathname === '/api/submit' && req.method === 'POST') return submit(req, env);
    if (url.pathname === '/api/plan') return json(PUBLIC_PLAN);
    if (url.pathname.startsWith('/api/solo/')) return solo(req, env, url);
    if (url.pathname === '/results' || url.pathname === '/results.csv') {
      if (!env.ADMIN_KEY || url.searchParams.get('key') !== env.ADMIN_KEY) return new Response('Not found', { status: 404 });
      const subs = await loadAll(env);
      if (url.pathname === '/results.csv') return new Response(toCsv(subs), { headers: {
        'content-type': 'text/csv; charset=utf-8', 'content-disposition': 'attachment; filename="listening_results.csv"', 'cache-control': 'no-store' } });
      return new Response(summaryHtml(subs, url.searchParams.get('key')), { headers: { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store' } });
    }
    return env.ASSETS.fetch(req);
  },
};

const json = (obj, status = 200) => new Response(JSON.stringify(obj), { status, headers: { 'content-type': 'application/json', 'cache-control': 'no-store' } });

// ---------- solo rounds ----------
const SOLO_ADMIN = ['/api/solo/new', '/api/solo/panel', '/api/solo/end'];
async function solo(req, env, url) {
  const admin = SOLO_ADMIN.includes(url.pathname);
  if (admin && (!env.ADMIN_KEY || url.searchParams.get('key') !== env.ADMIN_KEY)) return json({ ok: false, error: 'not found' }, 404);
  if (!['/api/solo/phone', '/api/solo/cmd', ...SOLO_ADMIN].includes(url.pathname)) return json({ ok: false, error: 'not found' }, 404);
  const stub = env.SOLO.get(env.SOLO.idFromName('solo'));
  const res = await stub.fetch(new Request(req.url, { method: req.method, headers: req.headers, body: req.method === 'POST' ? await req.text() : undefined }));
  if (url.pathname === '/api/solo/new' && res.ok) {                // keep the orders for the results page
    const j = await res.clone().json();
    if (j.ok) await env.RESP.put(`solo:${j.round.id}`, JSON.stringify(j.round));
  }
  if (url.pathname === '/api/solo/cmd' && res.ok) {
    const j = await res.clone().json();
    if (j.ok && j.pick) await env.RESP.put(`pick:${j.pick.round}:${Date.now()}`, JSON.stringify(j.pick));
  }
  return res;
}

// What a solo phone may ask the panel to play: rate items (A1..), solo blind samples (B1..), tune tracks (T1..).
export const SOLO_ITEMS = [
  ...RATE.filter(p => p.solo !== false).flatMap(p => p.items.map((_, k) => `${p.id}${k + 1}`)),
  ...SOLO_BLIND.flatMap(p => p.sample_ids.map((_, k) => `${p.id}${k + 1}`)),
  ...(TUNE ? PLAN.tracks.map((_, k) => `T${k + 1}`) : []),
];
const isRateItem = item => RATE.some(p => item[0] === p.id);
const okGain = (v, [lo, hi]) => typeof v === 'number' && Number.isFinite(v) && v >= lo && v <= hi && Math.abs(v * 10 - Math.round(v * 10)) < 1e-6;
function randInt(n) { const a = new Uint32Array(1); crypto.getRandomValues(a); return a[0] % n; }
function shuffled(xs) { const a = [...xs]; for (let i = a.length - 1; i > 0; i--) { const j = randInt(i + 1); [a[i], a[j]] = [a[j], a[i]]; } return a; }

// One shared room: at most one solo round runs at a time. Strongly consistent, unlike KV, so a tap on the
// phone reaches the panel within one poll (~0.7 s) wherever the two connect from.
export class SoloRoom {
  constructor(ctx) { this.ctx = ctx; this.s = null; }
  async load() {
    if (!this.s) this.s = (await this.ctx.storage.get('s')) || { nextN: 1, round: null, cmd: { seq: 0 }, panel: {}, panelSeen: 0, phoneSeen: 0, fails: [] };
    return this.s;
  }
  async save() { await this.ctx.storage.put('s', this.s); }
  async fetch(req) {
    const url = new URL(req.url), s = await this.load(), now = Date.now();
    const body = req.method === 'POST' ? await req.json().catch(() => ({})) : {};
    const p = url.pathname;
    if (p === '/api/solo/new' && req.method === 'POST') {
      if (!PLAN.sessions.solo || !SOLO_BLIND.length) return json({ ok: false, error: 'This test has no part a listener can run alone (solo needs automation).' }, 400);
      const partA = body.partA !== false;
      const code = String(1000 + randInt(9000));
      const orders = Object.fromEntries(SOLO_BLIND.map(b => [b.id, shuffled(b.samples)]));
      s.round = { id: `${now.toString(36)}-${crypto.randomUUID().slice(0, 6)}`, n: s.nextN++, code, partA,
        order: orders[SOLO_BLIND[0].id], orders, created: new Date(now).toISOString(), ended: false };
      s.cmd = { seq: 0 }; s.panel = {}; s.phoneSeen = 0; s.fails = [];
      await this.save();
      return json({ ok: true, round: s.round, cmd: s.cmd });
    }
    if (p === '/api/solo/panel' && req.method === 'POST') {
      s.panel = { ...(body.state || {}), t: now }; s.panelSeen = now;
      await this.save();
      return json({ ok: true, round: s.round, cmd: s.cmd, phone_age: s.phoneSeen ? (now - s.phoneSeen) / 1000 : null });
    }
    if (p === '/api/solo/end' && req.method === 'POST') {
      if (s.round) s.round.ended = true;
      await this.save();
      return json({ ok: true });
    }
    // phone: code check, with a lock-out after 10 wrong codes in 10 minutes
    s.fails = (s.fails || []).filter(t => now - t < 600000);
    if (s.fails.length >= 10) return json({ ok: false, error: 'Too many wrong codes. Wait a few minutes.' }, 429);
    const code = p === '/api/solo/phone' ? url.searchParams.get('code') : String(body.code || '');
    if (!s.round || code !== s.round.code) {
      s.fails.push(now); await this.save();
      return json({ ok: false, error: 'No solo round with this code. Check the code on the PC.' }, 404);
    }
    if (s.round.ended) return json({ ok: false, error: 'This solo round was ended on the PC.' }, 410);
    const r = s.round;
    if (p === '/api/solo/cmd' && req.method === 'POST') {
      const item = String(body.item || '');
      if (!['play', 'stop', 'gain', 'pick'].includes(body.action)) return json({ ok: false, error: 'action' }, 400);
      if (body.action === 'play' && (!SOLO_ITEMS.includes(item) || (!r.partA && isRateItem(item)))) return json({ ok: false, error: 'item' }, 400);
      if (['gain', 'pick'].includes(body.action)) {
        if (!TUNE) return json({ ok: false, error: 'This test has no levels the kit can set (no automation).' }, 400);
        if (!(okGain(body.out1, GAIN_RANGE.out1) && okGain(body.out2, GAIN_RANGE.out2)))
          return json({ ok: false, error: `Out 1 must be ${GAIN_RANGE.out1.join('..')} dB and Out 2 ${GAIN_RANGE.out2.join('..')} dB, in 0.1 dB steps` }, 400);
      }
      if (body.action === 'pick') {                                // a setting the listener chose by ear: kept for the results
        const pick = { round: r.id, n: r.n, out1: body.out1, out2: body.out2, track: String(body.track || '').slice(0, 4),
          note: String(body.note || '').slice(0, 300), t: new Date(now).toISOString() };
        r.picks = [...(r.picks || []), pick];
        await this.save();
        return json({ ok: true, pick });
      }
      s.cmd = { seq: (s.cmd.seq || 0) + 1, action: body.action, item, t: now,
        ...(body.action === 'gain' ? { out1: body.out1, out2: body.out2 } : {}) };
    }
    s.phoneSeen = now;
    await this.save();
    const pn = s.panel || {};
    return json({ ok: true, id: r.id, n: r.n, partA: r.partA, cmd: { seq: s.cmd.seq, action: s.cmd.action, item: s.cmd.item },
      panel: { seq: pn.seq, state: pn.state, item: pn.item, msg: pn.msg, track: pn.track, elapsed: pn.elapsed, length: pn.length, gain: pn.gain },
      picks: (r.picks || []).map(({ out1, out2, track, note, t }) => ({ out1, out2, track, note, t })),
      panel_online: now - s.panelSeen < 8000 });
  }
}

async function submit(req, env) {
  const text = await req.text();
  if (text.length > 20000) return json({ ok: false, error: 'too large' }, 413);
  let body; try { body = JSON.parse(text); } catch { return json({ ok: false, error: 'bad json' }, 400); }
  const a = body && body.answers;
  const r = validate(a);
  if (r) return json({ ok: false, error: r }, 400);
  const clean = sanitize(a);
  const id = `${Date.now().toString(36)}-${crypto.randomUUID().slice(0, 8)}`;
  const rec = { id, submitted: new Date().toISOString(), answers: clean };
  await env.RESP.put(`r:${id}`, JSON.stringify(rec));
  return json({ ok: true, id });
}

// A part the listener did not run: its run key says "no". Answers are only required when it may be skipped
// (an optional part, or a rate part a solo listener may leave out).
const notRun = (p, a) => !!p.run_key && a[p.run_key] === 'no';
const skipped = (p, a) => notRun(p, a) && (p.optional || (p.kind === 'rate' && a.seat === 'S'));

function inRange(v, [lo, hi]) { return Number.isInteger(v) && v >= lo && v <= hi; }
export function validate(a) {
  if (!a || typeof a !== 'object') return 'no answers';
  if (!inRange(a.session, [1, 100])) return 'session number';
  if (![...SEATS, 'S'].includes(a.seat)) return 'seat';
  if (a.seat === 'S' && (typeof a.solo_id !== 'string' || !/^[a-z0-9-]{4,40}$/.test(a.solo_id))) return 'solo round';
  for (const q of PLAN.listener_questions) if (typeof a[q.id] !== 'string') return q.id;
  for (const p of RATED) {
    if (skipped(p, a)) continue;
    for (const it of itemsOf(p)) for (const q of p.questions) if (!inRange(a[`${p.id}_${it}_${q}`], rangeOf(q))) return `${p.id} ${it} ${q}`;
  }
  return null;
}
function sanitize(a) {
  const out = {};
  for (const [k, v] of Object.entries(a)) {
    if (!/^[A-Za-z0-9_]{1,40}$/.test(k)) continue;
    if (typeof v === 'number' && Number.isFinite(v)) out[k] = v;
    else if (typeof v === 'string') out[k] = v.slice(0, 1000);
  }
  return out;
}

async function loadAll(env) {
  const subs = []; let cursor;
  do {
    const page = await env.RESP.list({ prefix: 'r:', cursor });
    const vals = await Promise.all(page.keys.map(k => env.RESP.get(k.name, 'json')));
    subs.push(...vals.filter(Boolean));
    cursor = page.list_complete ? undefined : page.cursor;
  } while (cursor);
  subs.sort((x, y) => x.submitted.localeCompare(y.submitted));
  const solos = {};
  const sl = await env.RESP.list({ prefix: 'solo:' });
  (await Promise.all(sl.keys.map(k => env.RESP.get(k.name, 'json')))).filter(Boolean).forEach(r => { solos[r.id] = r; });
  SOLO_ROUNDS = solos;
  const pl = await env.RESP.list({ prefix: 'pick:' });
  PICKS = (await Promise.all(pl.keys.map(k => env.RESP.get(k.name, 'json')))).filter(Boolean).sort((x, y) => x.t.localeCompare(y.t));
  return subs;
}
let SOLO_ROUNDS = {}, PICKS = [];
// The hidden order of a blind part: group sessions from the plan's rows, solo rounds from their stored random order.
function orderOf(a, p) {
  if (a.seat !== 'S') return p.orders[orderRow(p, a.session) - 1];
  const r = SOLO_ROUNDS[a.solo_id] || {};
  return (r.orders || {})[p.id] || (p === SOLO_BLIND[0] && r.order) || p.samples.map(() => '?');
}
const orderName = a => (a.seat === 'S' ? 'solo ' + (SOLO_BLIND[0] ? orderOf(a, SOLO_BLIND[0]).join('') : '')
  : String(BLIND[0] ? orderRow(BLIND[0], a.session) : ''));

// One row per answer, with the hidden condition filled in from the orders.
const LISTENER_COLS = ['group_member', 'experience', 'hearing'];        // fixed order (columns of the paper template)
function listenerValue(a, q) {
  const v = a[q.id], f = q.follow_up;
  return f && v === f.when ? `${v}: ${a[f.key] || ''}` : v;
}
function rows(subs) {
  const out = [];
  for (const s of subs) {
    const a = s.answers;
    const base = { id: s.id, submitted: s.submitted, listener: `${a.session}${a.seat}`, session: a.session, seat: a.seat, date: s.submitted.slice(0, 10) };
    for (const q of PLAN.listener_questions) base[q.id] = listenerValue(a, q);
    const push = (part, item, condition, attribute, score) => out.push({ ...base, part, item, condition, attribute, score });
    for (const p of PARTS) {
      if (!p.questions.length) continue;
      if (p.kind === 'rate') {
        if (!notRun(p, a)) for (const it of p.items) for (const q of p.questions) push(p.id, it.id, PLAN.design_label, q, a[`${p.id}_${it.id}_${q}`]);
        if (p.note_key && a[p.note_key]) push(p.id, 'note', PLAN.design_label, 'comment', a[p.note_key]);
        continue;
      }
      if (notRun(p, a)) continue;
      const ob = orderOf(a, p);
      p.sample_ids.forEach((smp, i) => {
        for (const q of p.questions) push(p.id, smp, ob[i], q, a[`${p.id}_${smp}_${q}`]);
        if (p.comment && a[`${p.id}_comment_${smp}`]) push(p.id, smp, ob[i], 'comment', a[`${p.id}_comment_${smp}`]);
        if (a[`solo_plays_${p.id}${i + 1}`]) push(p.id, smp, ob[i], 'times_played', a[`solo_plays_${p.id}${i + 1}`]);
      });
      const v = p.final_key ? a[p.final_key] : null;
      if (p.final === 'best' && v != null) push(p.id, 'best', v === 'no difference' ? 'none' : ob[Number(v) - 1], 'best_sample', v);
      if (p.final === 'preference' && v) push(p.id, 'preference', v === 'no difference' ? 'none' : ob[p.sample_ids.indexOf(v)], 'preferred', v);
    }
    for (const q of PLAN.closing_questions) if (a[q.key]) push('end', q.csv_item || q.id, '', 'comment', a[q.key]);
  }
  return out;
}

const COLS = ['listener', 'session', 'seat', 'date',
  ...LISTENER_COLS.filter(c => PLAN.listener_questions.some(q => q.id === c)),
  ...PLAN.listener_questions.map(q => q.id).filter(c => !LISTENER_COLS.includes(c)),
  'part', 'item', 'condition', 'attribute', 'score', 'id', 'submitted'];
const csvCell = v => { const s = v == null ? '' : String(v); return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
function pickRows() {
  return PICKS.flatMap(p => ['out1', 'out2'].map(k => ({ listener: `${p.n}S`, session: p.n, seat: 'S', date: p.t.slice(0, 10), part: 'tune',
    item: p.track || 'pick', condition: p.note || '', attribute: `${k}_db`, score: p[k], submitted: p.t })));
}
function toCsv(subs) { return [COLS.join(','), ...[...rows(subs), ...pickRows()].map(r => COLS.map(c => csvCell(r[c])).join(','))].join('\n') + '\n'; }

// ---------- summary page ----------
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
function stats(xs) {
  const v = xs.filter(x => typeof x === 'number');
  if (!v.length) return { n: 0, m: '–', sd: '–' };
  const m = v.reduce((s, x) => s + x, 0) / v.length;
  const sd = v.length > 1 ? Math.sqrt(v.reduce((s, x) => s + (x - m) ** 2, 0) / (v.length - 1)) : 0;
  return { n: v.length, m: m.toFixed(2), sd: sd.toFixed(2) };
}
const cell = st => `<td>${st.m}<span class="sd"> ± ${st.sd}</span></td>`;
const fmtVal = (k, v) => { const st = PLAN.settings[k] || {}; return `${typeof v === 'number' ? String(v).replace('-', '−') : v}${st.unit ? ' ' + st.unit : ''}`; };
function conditionText(c) {     // "bass −5.8 dB · woofer −11.6 dB (−7.8 dB until 2026-11-26)"; a change the label already names is not repeated
  const ch = Object.entries(c.changes).map(([k, v]) => {
    const old = c.history.filter(h => h.settings[k] !== v).map(h => `${fmtVal(k, h.settings[k])} until ${h.until}`);
    return !old.length && c.label.includes(fmtVal(k, v)) ? null : `${k} ${fmtVal(k, v)}${old.length ? ` (${old.join(', ')})` : ''}`;
  }).filter(Boolean);
  return [c.label, ...ch].join(' · ');
}

function summaryHtml(subs, key) {
  const R = rows(subs).filter(r => r.attribute !== 'comment' && r.attribute !== 'times_played');
  const pick = f => R.filter(f).map(r => r.score);
  const listeners = subs.map(s => `${s.answers.session}${s.answers.seat}`);
  const dupes = [...new Set(listeners.filter((n, i) => listeners.indexOf(n) !== i))];
  const t = PLAN.test;
  const hasOverall = p => p.questions.includes('overall');
  const title = p => esc(p.title || 'Part ' + p.id);

  const rateHtml = RATE.filter(p => p.questions.length).map(p => `<h2>${title(p)} · the design</h2>
    <div class="wrap"><table><tr><th></th>${p.items.map(i => `<th>${esc(i.id)}</th>`).join('')}<th>all tracks</th></tr>
    ${p.questions.map(q => `<tr><th>${q}</th>${p.items.map(i => cell(stats(pick(r => r.part === p.id && r.item === i.id && r.attribute === q)))).join('')}
      ${cell(stats(pick(r => r.part === p.id && r.attribute === q)))}</tr>`).join('')}</table></div>`).join('');

  const blindHtml = BLIND.filter(p => p.questions.length).map(p => {
    const fin = { best: ['chosen best', 'best_sample'], preference: ['preferred', 'preferred'] }[p.final];
    const head = `<tr><th>condition</th>${p.questions.map(q => `<th>${q}</th>`).join('')}${fin ? `<th>${fin[0]}</th>` : ''}</tr>`;
    const body = Object.entries(p.conditions).map(([cn, c]) => `<tr><th>${esc(cn)} <span class="sd">${esc(conditionText(c))}</span></th>
      ${p.questions.map(q => cell(stats(pick(r => r.part === p.id && r.condition === cn && r.attribute === q)))).join('')}
      ${fin ? `<td>${R.filter(r => r.part === p.id && r.attribute === fin[1] && r.condition === cn).length}</td>` : ''}</tr>`).join('');
    const none = fin ? `<tr><th>no difference</th>${p.questions.map(() => '<td></td>').join('')}<td>${R.filter(r => r.part === p.id && r.attribute === fin[1] && r.condition === 'none').length}</td></tr>` : '';
    return `<h2>${title(p)}</h2><div class="wrap"><table>${head}${body}${none}</table></div>`;
  }).join('');

  const seatCols = [...RATE.filter(hasOverall).map(p => [`Part ${p.id}`, r => r.part === p.id && r.attribute === 'overall']),
    ...BLIND.filter(hasOverall).map(p => { const d = Object.keys(p.conditions).find(c => p.conditions[c].design);
      return d ? [`Part ${p.id}, ${d}`, r => r.part === p.id && r.condition === d && r.attribute === 'overall'] : null; }).filter(Boolean)];
  const seatHtml = seatCols.length ? `<h2>By seat · overall 0–10</h2><div class="wrap"><table><tr><th>seat</th>${seatCols.map(c => `<th>${esc(c[0])}</th>`).join('')}</tr>
    ${PLAN.sessions.seats.map(st => `<tr><th>${esc(st.label)}</th>${seatCols.map(([, f]) => cell(stats(pick(r => r.seat === st.id && f(r))))).join('')}</tr>`).join('')}</table></div>` : '';

  // Consistency: a blind part that plays one condition twice should get about the same overall score both times.
  const rep = BLIND.find(p => hasOverall(p) && new Set(p.samples).size < p.samples.length);
  const shown = PLAN.listener_questions.filter(q => !q.follow_up);
  const perL = subs.map(s => {
    const a = s.answers;
    let repCells = '';
    if (rep) {
      const ob = orderOf(a, rep), c = ob.find((x, i) => ob.indexOf(x) !== i);
      const sc = ob.map((x, i) => (x === c ? a[`${rep.id}_${rep.sample_ids[i]}_overall`] : null)).filter(x => x != null);
      const diff = sc.length > 1 ? Math.abs(sc[0] - sc[1]) : '';
      repCells = `<td>${sc.join(' / ')}</td><td class="${diff > 3 ? 'bad' : ''}">${diff}${diff > 3 ? ' (inconsistent)' : ''}</td>`;
    }
    const rateMean = RATE.filter(hasOverall).map(p => (notRun(p, a) ? 'skipped' : stats(p.items.map(i => a[`${p.id}_${i.id}_overall`])).m));
    return `<tr><td>${a.session}${esc(a.seat)}</td><td>${esc(orderName(a))}</td>${shown.map(q => `<td>${esc(a[q.id])}</td>`).join('')}
      ${rateMean.map(m => `<td>${m}</td>`).join('')}${repCells}<td class="sd">${esc(s.submitted.slice(11, 16))} UTC</td></tr>`;
  }).join('');
  const perHead = `<tr><th>session + seat</th><th>order</th>${shown.map(q => `<th>${esc(q.id.replace('_', ' '))}</th>`).join('')}
    ${RATE.filter(hasOverall).map(p => `<th>Part ${p.id} overall</th>`).join('')}${rep ? `<th>${rep.id} repeat scores</th><th>|difference|</th>` : ''}<th>sent</th></tr>`;
  const comments = rows(subs).filter(r => r.attribute === 'comment').map(r =>
    `<li><b>${esc(r.listener)}</b> <span class="sd">${r.part} ${r.item}${r.condition ? ' · ' + r.condition : ''}</span>: ${esc(r.score)}</li>`).join('');
  const tuneHtml = TUNE ? `<h2>Tuning by ear (solo, chosen by hand, not blind)</h2>
<p class="sd">Settings the listener saved on the tune page. Design: Out 1 ${PLAN.design[OUT_SETTING.out1]} dB, Out 2 ${PLAN.design[OUT_SETTING.out2]} dB.</p>
<div class="wrap"><table><tr><th>listener</th><th>Out 1</th><th>Out 2</th><th>track</th><th>note</th><th>saved</th></tr>${PICKS.map(p =>
  `<tr><td>${p.n}S</td><td>${p.out1} dB</td><td>${p.out2} dB</td><td>${esc(p.track)}</td><td>${esc(p.note)}</td><td class="sd">${esc(p.t.slice(0, 16).replace('T', ' '))} UTC</td></tr>`).join('') || '<tr><td colspan="6" class="sd">none yet</td></tr>'}</table></div>` : '';

  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex"><title>Listening Test Results</title><style>
:root{--bg:#fff;--text:#1b1c1e;--muted:#666a70;--line:#dcdde0;--bad:#b3261e;--accent:#1f5fbf}
@media (prefers-color-scheme:dark){:root{--bg:#141517;--text:#ececee;--muted:#9a9ca3;--line:#34363b;--bad:#ff8a80;--accent:#6aa3ff}}
body{margin:0;background:var(--bg);color:var(--text);font:15px/1.45 system-ui,sans-serif}main{max-width:900px;margin:0 auto;padding:16px}
table{border-collapse:collapse;width:100%;margin:8px 0 18px;font-variant-numeric:tabular-nums}th,td{border-bottom:1px solid var(--line);padding:6px 8px;text-align:left;white-space:nowrap}
.wrap{overflow-x:auto}.sd{color:var(--muted);font-size:12px}.bad{color:var(--bad);font-weight:600}h2{margin:22px 0 4px;font-size:18px}
a{color:var(--accent)}p{margin:4px 0}</style></head><body><main>
<h1>${esc(t.title)} · results</h1>
<p class="sd">${esc([t.group, t.course, t.room].filter(Boolean).join(' · '))}</p>
<p>${subs.length} submission(s).${SOLO_BLIND.length ? ' Seat S = a solo round (one listener alone; the panel made the changes, parts that need a hand outside are not run).' : ''} Values are mean ± standard deviation. Amount scales: −2 far too little, 0 just right, +2 far too much.
<a href="/results.csv?key=${encodeURIComponent(key)}">Download CSV</a> · reload the page for new answers.</p>
${dupes.length ? `<p class="bad">Session + seat used more than once: ${dupes.join(', ')}. Check the sheets; both submissions are kept.</p>` : ''}
${rateHtml}${seatHtml}${blindHtml}
<h2>Per listener</h2><div class="wrap"><table>${perHead}${perL}</table></div>
${tuneHtml}
<h2>Comments</h2><ul>${comments || '<li class="sd">none yet</li>'}</ul>
</main></body></html>`;
}
