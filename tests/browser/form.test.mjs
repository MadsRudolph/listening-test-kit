// The phone form in a real browser: the new form (built from the plan) must behave exactly like the frozen
// System D form. Both are served with their own server, in-process, and filled in with the same choices; the
// stored answers must be identical and every page must say the same thing.
// Needs playwright-core (npm install) and a Chromium (CHROMIUM=/path, default /usr/bin/chromium); skipped otherwise.
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { join } from 'node:path';
import { test } from 'node:test';
import { FakeKV, ROOT, loadWorker, makeEnv } from '../worker/harness.mjs';

// A Chromium: CHROMIUM, else /usr/bin/chromium, else the one `npx playwright-core install chromium` put in place.
const CHROMIUM = process.env.CHROMIUM || (existsSync('/usr/bin/chromium') ? '/usr/bin/chromium' : null);
let chromium = null;
try { ({ chromium } = await import('playwright-core')); } catch { /* not installed */ }
let ready = false;
if (chromium) {
  try { const b = await chromium.launch(CHROMIUM ? { executablePath: CHROMIUM } : {}); await b.close(); ready = true; } catch { /* no browser */ }
}
const launch = () => chromium.launch(CHROMIUM ? { executablePath: CHROMIUM } : {});

const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript' };
/** A worker plus its static files, on a local port. `files` maps a URL path to a file. */
async function serve(mod, files) {
  const kv = new FakeKV(), env = makeEnv(mod, kv);
  env.ASSETS = { fetch: async req => {
    const p = new URL(req.url).pathname, f = files[p] || files[p + '.html'];
    if (!f) return new Response('not found', { status: 404 });
    return new Response(readFileSync(f), { headers: { 'content-type': TYPES[f.slice(f.lastIndexOf('.'))] || 'application/octet-stream' } });
  } };
  const srv = createServer(async (req, res) => {
    const chunks = []; for await (const c of req) chunks.push(c);
    const r = await mod.default.fetch(new Request('http://x' + req.url, { method: req.method, headers: req.headers,
      body: ['GET', 'HEAD'].includes(req.method) ? undefined : Buffer.concat(chunks) }), env);
    res.writeHead(r.status, Object.fromEntries(r.headers)); res.end(Buffer.from(await r.arrayBuffer()));
  });
  await new Promise(r => srv.listen(0, '127.0.0.1', r));
  return { url: `http://127.0.0.1:${srv.address().port}`, kv, close: () => srv.close() };
}

function hash(s) { let h = 2166136261; for (const c of s) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return h >>> 0; }

/** Fill the form from start to "Send". Every choice depends only on (seed, field name), never on page order. */
async function fill(page, url, { seed, session, seat, runC, solo }) {
  const pick = (name, n) => hash(`${seed}:${name}`) % n;
  await page.goto(url + '/');
  await page.evaluate(() => localStorage.clear());
  await page.reload();
  await page.waitForSelector('#app h1, #app h2');
  const trace = [];
  for (let guard = 0; guard < 40; guard++) {
    const where = (await page.textContent('#where')).trim();
    if (await page.$('[name="mode"][value="group"]')) await page.click(`label:has([name="mode"][value="${solo ? 'solo' : 'group'}"])`);
    if (await page.$('#session')) await page.fill('#session', String(session));
    if (await page.$('#solo_code')) await page.fill('#solo_code', solo.code);
    if (solo && await page.$('#soloBox')) await page.waitForFunction(() => /Finished/.test(document.querySelector('#soloBox').textContent), null, { timeout: 8000 })
      .catch(async e => { throw new Error(`no 'Finished' on "${where}": box says "${await page.textContent('#soloBox')}"`); });
    for (let pass = 0; pass < 2; pass++) {                       // a choice may add a field (hearing -> "Which?")
      const names = await page.$$eval('#app fieldset[data-name]', fs => fs.map(f => f.dataset.name));
      for (const name of names) {
        if (name === 'mode' || name === 'solo_code') continue;
        const values = await page.$$eval(`#app input[name="${name}"]`, xs => xs.map(x => x.value));
        const v = name === 'seat' ? seat : /_run$/.test(name) ? (runC ? 'yes' : 'no') : values[pick(name, values.length)];
        await page.click(`#app label:has(input[name="${name}"][value="${v}"])`);
      }
      for (const id of await page.$$eval('#app textarea, #app input[type=text]', xs => xs.map(x => x.id))) {
        if (pick(id, 3) === 0) await page.fill('#' + id, `Note ${id}, "quoted", and a comma`);
      }
    }
    trace.push({ where, text: (await page.innerText('#app')).replace(/\s+/g, ' ').replace(/\b\d{4}\b/g, 'CODE').trim() });
    const label = (await page.textContent('#next')).trim();
    const before = await page.innerHTML('#app');
    await page.click('#next');
    if (label === 'Send answers') { await page.waitForSelector('.done'); return trace; }
    await page.waitForFunction(h => document.querySelector('#app').innerHTML !== h || document.querySelector('#steperr')?.textContent, before);
    const err = await page.textContent('#steperr').catch(() => '');
    assert.ok(!err, `stuck on "${where}": ${err}`);
  }
  throw new Error('the form never reached Send');
}

test('System D: the new form stores the same answers and shows the same pages as the frozen form', { skip: !ready && 'needs playwright-core and Chromium' }, async () => {
  const OLD = await serve(await loadWorker({ file: join(ROOT, 'tests/legacy/worker_v0.js') }), { '/': join(ROOT, 'tests/legacy/index_v0.html') });
  const NEW = await serve(await loadWorker({ definition: 'examples/system-d/test.json' }),
    { '/': join(ROOT, 'web/public/index.html'), '/steps.js': join(ROOT, 'web/public/steps.js') });
  const browser = await launch();
  try {
    const ctx = await browser.newContext({ viewport: { width: 390, height: 844 } });
    const page = await ctx.newPage();
    const runs = [{ seed: 1, session: 1, seat: 'L', runC: true }, { seed: 2, session: 2, seat: 'M', runC: true },
      { seed: 3, session: 5, seat: 'R', runC: false }, { seed: 4, session: 9, seat: 'M', runC: true }];
    const textDiffs = new Set();
    for (const run of runs) {
      const a = await fill(page, OLD.url, run), b = await fill(page, NEW.url, run);
      assert.deepEqual(b.map(s => s.where.replace(/ · \d\/2$/, '')), a.map(s => s.where), `pages, run ${run.seed}`);
      a.forEach((s, i) => { if (s.text !== b[i].text) textDiffs.add(`${s.where}\n  old: ${s.text}\n  new: ${b[i].text}`); });
    }
    const stored = kv => [...kv.m.entries()].filter(([k]) => k.startsWith('r:')).map(([, v]) => JSON.parse(v).answers);
    assert.equal(stored(NEW.kv).length, runs.length);
    assert.deepEqual(stored(NEW.kv), stored(OLD.kv));
    // Wording that changed on purpose: the start page computes the time from the tracks instead of "35 minutes".
    const unexpected = [...textDiffs].filter(d => !d.startsWith('Start\n'));
    assert.deepEqual(unexpected, [], unexpected.join('\n\n'));
    for (const d of textDiffs) console.log('expected difference:\n' + d);
  } finally { await browser.close(); OLD.close(); NEW.close(); }
});

/** A stand-in for the control panel: carries out each tap at once and reports the excerpt as finished. */
function fakePanel(url, key) {
  let handled = 0, stop = false;
  const post = (path, body) => fetch(`${url}${path}?key=${key}`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) }).then(r => r.json());
  const loop = async () => {
    let state = { seq: 0, state: 'idle' };
    while (!stop) {
      const j = await post('/api/solo/panel', { state });
      const c = j.cmd || {};
      if (c.seq > handled) { handled = c.seq; state = { seq: c.seq, state: c.action === 'stop' ? 'stopped' : 'done', item: c.item }; }
      await new Promise(r => setTimeout(r, 100));
    }
  };
  // like the real panel: start counting from the new round's command number, then listen
  return { start: async partA => { const j = await post('/api/solo/new', { partA }); handled = j.cmd.seq; loop(); return j; },
    stop: () => { stop = true; } };
}

test('System D solo round: the new form stores the same answers as the frozen form', { skip: !ready && 'needs playwright-core and Chromium' }, async () => {
  const OLD = await serve(await loadWorker({ file: join(ROOT, 'tests/legacy/worker_v0.js') }), { '/': join(ROOT, 'tests/legacy/index_v0.html') });
  const NEW = await serve(await loadWorker({ definition: 'examples/system-d/test.json' }),
    { '/': join(ROOT, 'web/public/index.html'), '/steps.js': join(ROOT, 'web/public/steps.js') });
  const browser = await launch();
  const panels = [];
  try {
    const page = await (await browser.newContext({ viewport: { width: 390, height: 844 } })).newPage();
    for (const partA of [false, true]) {
      const got = [];
      for (const srv of [OLD, NEW]) {
        const panel = fakePanel(srv.url, 'test-admin-key'); panels.push(panel);
        const { round } = await panel.start(partA);
        await fill(page, srv.url, { seed: 10 + partA, session: 0, seat: null, runC: false, solo: { code: round.code } });
        panel.stop();
        const recs = [...srv.kv.m.entries()].filter(([k]) => k.startsWith('r:')).map(([, v]) => JSON.parse(v).answers);
        const a = { ...recs[recs.length - 1] };
        delete a.solo_id; delete a.solo_code;                 // random per round
        got.push(a);
      }
      assert.deepEqual(got[1], got[0], `solo, Part A ${partA ? 'on' : 'off'}`);
      assert.equal(got[1].seat, 'S');
      assert.equal(got[1].C_run, 'no');
      assert.equal(got[1].A_run, partA ? 'yes' : 'no');
      assert.ok(got[1].solo_plays_B4 >= 1 && got[1].solo_heard_B4 === 1);
    }
  } finally { panels.forEach(p => p.stop()); await browser.close(); OLD.close(); NEW.close(); }
});
