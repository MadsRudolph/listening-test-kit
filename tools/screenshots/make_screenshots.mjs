// Screenshots for the README, from a rehearsal with made-up data (never real answers).
//
// Needs: the Worker running locally (cd web && npx wrangler dev --port 8787 --persist-to <empty dir>, with
// ADMIN_KEY in web/.dev.vars), the panel in test mode pointed at it (LISTENING_BASE=http://localhost:8787
// python3 control_panel.py --test --port 8790 --settings <demo settings with local demo tracks>), the same
// key in web/.admin-key, and playwright-core (npm i playwright-core) with a Chromium.
//   node tools/screenshots/make_screenshots.mjs  [--chromium /usr/bin/chromium]
// Writes docs/screenshots/*.png.
import { mkdirSync, readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..');
const OUT = join(ROOT, 'docs/screenshots');
const WORKER = process.env.WORKER || 'http://localhost:8787';
const PANEL = process.env.PANEL || 'http://127.0.0.1:8790';
const KEY = readFileSync(join(ROOT, 'web/.admin-key'), 'utf8').trim();
const exe = process.argv.includes('--chromium') ? process.argv[process.argv.indexOf('--chromium') + 1] : '/usr/bin/chromium';
const require = createRequire(join(process.cwd(), 'x.js'));
const { chromium } = require('playwright-core');
const PLAN = (await import(pathToFileURL(join(ROOT, 'web/src/plan.js')).href)).default;
mkdirSync(OUT, { recursive: true });
const sleep = ms => new Promise(r => setTimeout(r, ms));
const post = async (url, body) => (await fetch(url, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) })).json();

// ---------- made-up but plausible answers: the design scores best, L reads "too little bass", H "too much" ----------
let seed = 7;
const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
const jitter = (v, lo, hi) => Math.max(lo, Math.min(hi, Math.round(v + (rnd() - 0.5) * 2.2)));
function demoAnswers(session, seat, extra = {}) {
  const a = { session, seat, hearing: 'no', experience: ['none', 'music', 'audio'][Math.floor(rnd() * 3)], group_member: rnd() < 0.3 ? 'yes' : 'no', ...extra };
  const B = PLAN.parts.find(p => p.id === 'B'), C = PLAN.parts.find(p => p.id === 'C');
  const typical = { bass_amount: 0, bass_quality: 4, natural: 4, treble_amount: 0, treble_smooth: 4, clarity: 4, overall: 8 };
  if (a.A_run !== 'no') for (const t of ['track1', 'track2', 'track3', 'track4']) for (const q of Object.keys(typical))
    a[`A_${t}_${q}`] = jitter(typical[q], q.endsWith('amount') ? -2 : q === 'overall' ? 0 : 1, q.endsWith('amount') ? 2 : q === 'overall' ? 10 : 5);
  const order = extra.order || B.orders[(session - 1) % B.orders.length];
  const bassOf = { L: -1, D: 0, H: 1 }, overallOf = { L: 7, D: 8.4, H: 7 };
  order.forEach((c, i) => { a[`B_sample${i + 1}_bass_amount`] = jitter(bassOf[c], -2, 2); a[`B_sample${i + 1}_overall`] = jitter(overallOf[c], 0, 10); });
  a.B_best = 1 + order.indexOf('D');
  if (!extra.C_run) {
    a.C_run = 'yes';
    const co = C.orders[(session - 1) % C.orders.length];
    ['X', 'Y'].forEach((s, i) => { a[`C_${s}_treble_amount`] = jitter(co[i] === 'R3' ? 1 : 0, -2, 2); a[`C_${s}_treble_smooth`] = jitter(co[i] === 'R3' ? 3 : 4, 1, 5); a[`C_${s}_overall`] = jitter(co[i] === 'R3' ? 7 : 8, 0, 10); });
    a.C_pref = co[0] === 'R8' ? 'X' : 'Y';
  }
  delete a.order;
  return a;
}
const comments = ['Bass a bit boomy on track 3', 'Voices very natural', 'Sample 3 had too much bass', 'Treble slightly sharp on the s sounds', 'Clear and detailed'];
for (let s = 1; s <= 6; s++) for (const seat of ['L', 'M', 'R']) {
  const a = demoAnswers(s, seat);
  if (rnd() < 0.35) a.last_change = comments[Math.floor(rnd() * comments.length)];
  const r = await post(`${WORKER}/api/submit`, { answers: a });
  if (!r.ok) throw new Error('demo submit failed: ' + r.error);
}

const browser = await chromium.launch({ executablePath: exe });
const desktop = await browser.newContext({ viewport: { width: 1400, height: 880 }, deviceScaleFactor: 1.5, colorScheme: 'light' });
const phone = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, colorScheme: 'light', isMobile: true, hasTouch: true });
const shot = async (page, name, opt = {}) => {
  if (opt.fullPage) await page.addStyleTag({ content: 'header.top, .solo { position: static !important; }' });   // sticky bars repeat in full-page captures
  await page.screenshot({ path: join(OUT, name), ...opt }); console.log('wrote', name);
};

// ---------- control panel: Steps (a Part B sample), Tracks ----------
const panel = await desktop.newPage();
await panel.goto(PANEL);
await panel.click('#nav button[data-v="steps"]');
await sleep(1500);
await shot(panel, 'panel-steps.png');
await panel.click('#nav button[data-v="tracks"]');
await sleep(1200);
await shot(panel, 'panel-tracks.png');

// ---------- phone form, group session: start page and a Part B sample ----------
const form = await phone.newPage();
await form.goto(WORKER + '/');
await form.evaluate(() => localStorage.clear());
await form.reload();
await sleep(500);
await shot(form, 'phone-start.png');
const draft = { answers: { mode: 'group', session: 3, seat: 'M', hearing: 'no', experience: 'music', group_member: 'no', B_sample2_bass_amount: 0, B_sample2_overall: 8 }, idx: 8 };
await form.evaluate(d => localStorage.setItem('lt-draft-v1', JSON.stringify(d)), draft);
await form.reload();
await sleep(500);
await shot(form, 'phone-part-b.png', { fullPage: true });

// ---------- solo round: started on the panel, driven from the phone ----------
await post(`${PANEL}/api/solo/start`, { partA: false });
const st = await (await fetch(`${PANEL}/api/solo`)).json();
const solo = await phone.newPage();
await solo.goto(WORKER + '/');
await solo.evaluate(d => localStorage.setItem('lt-draft-v1', JSON.stringify(d)), {
  answers: { mode: 'solo', solo_code: st.code, hearing: 'no', experience: 'audio', group_member: 'yes' }, idx: 0 });
await solo.reload();
await solo.click('#next');                                   // connects with the code, goes to Part B's intro
await sleep(800);
await solo.click('#next');                                   // sample 1: the phone starts it on the PC by itself
await sleep(5500);
await shot(solo, 'phone-solo-sample.png');
await panel.click('#nav button[data-v="solo"]');
await sleep(1500);
await shot(panel, 'panel-solo.png');

// ---------- tune page ----------
const tune = await phone.newPage();
await tune.goto(`${WORKER}/tune.html?code=${st.code}`);
await sleep(1500);
await tune.click('button[data-play="T3"]');
await sleep(2500);
await tune.click('button[data-step="out1"][data-d="0.5"]');
await tune.click('button[data-step="out1"][data-d="0.5"]');
await sleep(3000);
await tune.fill('#note', 'Tighter bass on track 3');
await tune.click('button[data-pick]');
await sleep(2000);
await shot(tune, 'phone-tune.png', { fullPage: true });

// a finished solo answer, so the results page shows a solo listener as well
const { round } = await post(`${WORKER}/api/solo/panel?key=${encodeURIComponent(KEY)}`, {});      // admin view: has the order
await post(`${WORKER}/api/submit`, { answers: demoAnswers(round.n, 'S', { solo_id: round.id, A_run: 'no', C_run: 'no', order: round.order }) });
await post(`${PANEL}/api/solo/end`, {});

// ---------- results page ----------
const res = await desktop.newPage();
await res.goto(`${WORKER}/results?key=${encodeURIComponent(KEY)}`);
await sleep(800);
await shot(res, 'results.png', { fullPage: true });

await browser.close();
