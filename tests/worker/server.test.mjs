// The Worker built from a test definition. Run: node --test tests/worker/   (or via python3 -m unittest)
//
// 1. Regression: built from examples/system-d/test.json it must behave exactly like the frozen System D server
//    (tests/legacy/worker_v0.js): byte-identical CSV from the same stored answers, the same accept/refuse answer
//    for every submission.
// 2. The solo round and the tune page, driven from the plan.
// 3. A second, different test (examples/crossover-demo) works with no code change.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { join } from 'node:path';
import { test } from 'node:test';
import { FakeKV, KEY, PYTHON, ROOT, answersFor, call, loadWorker, makeEnv, rng } from './harness.mjs';

function parseCsv(text) {                    // RFC 4180: quoted fields may hold commas, quotes and line breaks
  const rows = []; let row = [], f = '', q = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (q) { if (c === '"' && text[i + 1] === '"') { f += '"'; i++; } else if (c === '"') q = false; else f += c; }
    else if (c === '"') q = true;
    else if (c === ',') { row.push(f); f = ''; }
    else if (c === '\n') { row.push(f); rows.push(row); row = []; f = ''; }
    else f += c;
  }
  return rows;
}
const plan = def => JSON.parse(execFileSync(PYTHON, ['-m', 'kit', 'build', def], { cwd: ROOT }).toString());
const SYSD = plan('examples/system-d/test.json');
const OLD = await loadWorker({ file: join(ROOT, 'tests/legacy/worker_v0.js') });
const NEW = await loadWorker({ definition: 'examples/system-d/test.json' });

/** A store full of made-up results: every order row, skipped parts, solo rounds, tune picks. */
function filledKV(seed) {
  const r = rng(seed), kv = new FakeKV();
  let t = Date.UTC(2026, 10, 18, 9, 0, 0), i = 0;
  const put = answers => { const id = `rec${String(i++).padStart(3, '0')}`; t += 60000 + Math.floor(r() * 600000);
    kv.m.set(`r:${id}`, JSON.stringify({ id, submitted: new Date(t).toISOString(), answers })); };
  for (let session = 1; session <= 14; session++)
    for (const seat of ['L', 'M', 'R']) put(answersFor(SYSD, r, { session, seat, runOptional: r() < 0.7 }));
  const orders = [['D', 'L', 'H', 'D'], ['H', 'D', 'D', 'L'], ['L', 'H', 'D', 'D']];
  orders.forEach((order, k) => {
    const id = `solo${k}-abc`;
    kv.m.set(`solo:${id}`, JSON.stringify({ id, n: k + 1, code: '1234', partA: k !== 1, order, created: '2026-11-27T12:00:00.000Z', ended: true }));
    const a = answersFor(SYSD, r, { session: k + 1, seat: 'S', soloId: id, skipRate: k === 1, runOptional: false });
    put(a);
  });
  put(answersFor(SYSD, r, { session: 9, seat: 'S', soloId: 'gone-round', runOptional: false }));   // round record missing
  kv.m.set('pick:solo0-abc:1', JSON.stringify({ round: 'solo0-abc', n: 1, out1: -7.5, out2: -1, track: 'T3', note: 'tight, "punchy"', t: '2026-11-27T12:30:00.000Z' }));
  kv.m.set('pick:solo2-abc:2', JSON.stringify({ round: 'solo2-abc', n: 3, out1: -5.8, out2: 0, track: '', note: '', t: '2026-11-27T13:00:00.000Z' }));
  return kv;
}

test('System D: the CSV is byte-identical to the frozen server', async () => {
  for (const seed of [1, 2, 3, 42]) {
    const kv = filledKV(seed);
    const a = await call(OLD, makeEnv(OLD, kv), `/results.csv?key=${KEY}`);
    const b = await call(NEW, makeEnv(NEW, kv), `/results.csv?key=${KEY}`);
    assert.equal(a.status, 200);
    assert.ok(a.text.split('\n').length > 1500, 'a big enough data set');
    assert.equal(b.text, a.text, `seed ${seed}`);
  }
});

test('System D: the same submissions are accepted and refused, with the same reason', async () => {
  const r = rng(7), good = answersFor(SYSD, r, { session: 3, seat: 'M' });
  const soloGood = answersFor(SYSD, r, { session: 2, seat: 'S', soloId: 'abcd-12', skipRate: true, runOptional: false });
  const variants = [
    good, soloGood, null, 'text', {},
    { ...good, session: 0 }, { ...good, session: 101 }, { ...good, session: 2.5 }, { ...good, seat: 'X' }, { ...good, seat: 'S' },
    { ...good, hearing: 3 }, { ...good, experience: undefined },
    { ...good, A_track2_clarity: 6 }, { ...good, A_track4_overall: undefined }, { ...good, B_sample3_bass_amount: 3 },
    { ...good, C_X_overall: 11 }, { ...good, C_run: 'no', C_X_overall: undefined, C_Y_overall: undefined },
    { ...soloGood, solo_id: 'BAD ID!' }, { ...soloGood, A_run: 'yes' }, { ...good, A_run: 'no', A_track1_overall: undefined },
    { ...soloGood, B_sample1_overall: -1 },
  ];
  for (const [k, v] of variants.entries()) {
    const body = { answers: v };
    const a = await call(OLD, makeEnv(OLD), '/api/submit', { method: 'POST', body });
    const b = await call(NEW, makeEnv(NEW), '/api/submit', { method: 'POST', body });
    assert.equal(b.status, a.status, `variant ${k}`);
    assert.equal(b.json.ok, a.json.ok, `variant ${k}`);
    assert.equal(b.json.error, a.json.error, `variant ${k}`);
  }
});

test('System D: results page and access control', async () => {
  const env = makeEnv(NEW, filledKV(5));
  const page = await call(NEW, env, `/results?key=${KEY}`);
  assert.equal(page.status, 200);
  for (const s of ['System D listening test', 'Part B · woofer level', 'bass −5.8 dB · woofer −11.6 dB (−7.8 dB until 2026-11-26)', 'Rp 3.3 Ω</span>', 'the design</span>', 'Tuning by ear', 'repeat scores'])
    assert.ok(page.text.includes(s), s);
  assert.equal((await call(NEW, env, '/results?key=wrong')).status, 404);
  assert.equal((await call(NEW, env, '/results.csv')).status, 404);
  assert.equal((await call(NEW, env, '/api/solo/new', { method: 'POST', body: {} })).status, 404);
});

test('System D: a solo round from the plan', async () => {
  const env = makeEnv(NEW);
  const st = await call(NEW, env, `/api/solo/new?key=${KEY}`, { method: 'POST', body: { partA: true } });
  assert.equal(st.status, 200);
  const round = st.json.round;
  assert.deepEqual([...round.order].sort(), ['D', 'D', 'H', 'L']);
  assert.deepEqual(round.orders, { B: round.order });                 // only Part B can run solo; C needs a hand
  assert.equal(env.RESP.m.has(`solo:${round.id}`), true);
  const phone = await call(NEW, env, `/api/solo/phone?code=${round.code}`);
  assert.equal(phone.status, 200);
  assert.ok(!phone.text.includes('"order'), 'the phone never sees the order');
  const cmd = body => call(NEW, env, '/api/solo/cmd', { method: 'POST', body: { code: round.code, ...body } });
  for (const item of ['A1', 'A4', 'B1', 'B4', 'T1', 'T4']) assert.equal((await cmd({ action: 'play', item })).status, 200, item);
  for (const item of ['A5', 'B5', 'C1', 'T5', 'D1', '']) assert.equal((await cmd({ action: 'play', item })).status, 400, item);
  assert.equal((await cmd({ action: 'gain', out1: -5.8, out2: 0 })).status, 200);
  assert.equal((await cmd({ action: 'gain', out1: 0.5, out2: 0 })).status, 400);
  assert.equal((await cmd({ action: 'gain', out1: -3, out2: -6.5 })).status, 400);
  assert.match((await cmd({ action: 'gain', out1: -3.05, out2: 0 })).json.error, /Out 1 must be -18\.\.0 dB and Out 2 -6\.\.0 dB/);
  const pk = await cmd({ action: 'pick', out1: -7, out2: -1, track: 'T2', note: 'nice' });
  assert.equal(pk.status, 200);
  assert.equal([...env.RESP.m.keys()].filter(k => k.startsWith('pick:')).length, 1);
  const noA = await call(NEW, env, `/api/solo/new?key=${KEY}`, { method: 'POST', body: { partA: false } });
  const c2 = body => call(NEW, env, '/api/solo/cmd', { method: 'POST', body: { code: noA.json.round.code, ...body } });
  assert.equal((await c2({ action: 'play', item: 'A1' })).status, 400);
  assert.equal((await c2({ action: 'play', item: 'B2' })).status, 200);
});

// ---------- a second, different test ----------
const XO = plan('examples/crossover-demo/test.json');
const XW = await loadWorker({ definition: 'examples/crossover-demo/test.json' });

test('Crossover demo: answers are checked against its own parts and seats', async () => {
  const r = rng(11), good = answersFor(XO, r, { session: 4, seat: 'R' });
  const env = makeEnv(XW);
  const ok = await call(XW, env, '/api/submit', { method: 'POST', body: { answers: good } });
  assert.equal(ok.status, 200, ok.text);
  for (const [v, err] of [[{ ...good, seat: 'M' }, 'seat'], [{ ...good, seat: 'S', solo_id: 'abcd' }, null],
    [{ ...good, B_sample2_clarity: 9 }, 'B sample2 clarity'], [{ ...good, C_sample3_treble_amount: undefined }, 'C sample3 treble_amount'],
    [{ ...good, group_member: undefined }, null]]) {
    const res = await call(XW, env, '/api/submit', { method: 'POST', body: { answers: v } });
    assert.equal(res.json.error ?? null, err, JSON.stringify(err));
  }
});

test('Crossover demo: generated balanced orders decode in the CSV', async () => {
  const r = rng(12), kv = new FakeKV();
  for (let session = 1; session <= 12; session++) for (const seat of ['L', 'R']) {
    const id = `x${session}${seat}`;
    kv.m.set(`r:${id}`, JSON.stringify({ id, submitted: `2026-12-01T10:${String(session).padStart(2, '0')}:00.000Z`, answers: answersFor(XO, r, { session, seat }) }));
  }
  const csv = parseCsv((await call(XW, makeEnv(XW, kv), `/results.csv?key=${KEY}`)).text);
  const [head, ...rows] = csv, col = n => head.indexOf(n);
  assert.deepEqual(head.slice(0, 6), ['listener', 'session', 'seat', 'date', 'experience', 'hearing']);
  const C = XO.parts.find(p => p.id === 'C'), B = XO.parts.find(p => p.id === 'B');
  assert.equal(C.orders.length, 6);                                    // Williams design for 3 conditions
  for (const row of rows) {
    const s = Number(row[col('session')]), part = row[col('part')], item = row[col('item')];
    if (part === 'C' && item.startsWith('sample')) assert.equal(row[col('condition')], C.orders[(s - 1) % 6][Number(item.slice(6)) - 1]);
    if (part === 'B' && item.startsWith('sample')) assert.equal(row[col('condition')], B.orders[(s - 1) % 2][Number(item.slice(6)) - 1]);
    if (part === 'A' && row[col('attribute')] !== 'comment') assert.equal(row[col('condition')], 'LR4_T0');
  }
  const counts = {};
  for (const row of rows) if (row[col('part')] === 'C' && row[col('attribute')] === 'overall') counts[row[col('condition')]] = (counts[row[col('condition')]] || 0) + 1;
  assert.deepEqual(counts, { T0: 24, Tm2: 24, Tp2: 24 });             // balanced over 12 sessions × 2 seats
});

test('Crossover demo: no automation, so no solo round and no tune page', async () => {
  const env = makeEnv(XW);
  const r = await call(XW, env, `/api/solo/new?key=${KEY}`, { method: 'POST', body: {} });
  assert.equal(r.status, 400);
  assert.match(r.json.error, /solo needs automation/);
  const page = await call(XW, makeEnv(XW), `/results?key=${KEY}`);
  assert.ok(page.text.includes('Crossover type and tweeter level'));
  assert.ok(!page.text.includes('Tuning by ear'));
  assert.ok(!page.text.includes('Seat S'));
});
