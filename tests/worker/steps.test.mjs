// The phone form's pages (web/public/steps.js), built from the public plan the server hands out.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { buildSteps, minutes, soloRunAnswers } from '../../web/public/steps.js';
import { loadWorker } from './harness.mjs';

const SYSD = (await loadWorker({ definition: 'examples/system-d/test.json' })).PUBLIC_PLAN;
const XO = (await loadWorker({ definition: 'examples/crossover-demo/test.json' })).PUBLIC_PLAN;
const visible = (steps, a) => steps.filter(s => !(s.skip && s.skip(a))).map(s => s.id);

test('System D: the same pages in the same order as the old form', () => {
  const steps = buildSteps(SYSD);
  assert.deepEqual(steps.map(s => s.id), ['intro', 'A-track1', 'A-track2', 'A-track3', 'A-track4', 'A-note', 'B-intro', 'B-1', 'B-2', 'B-3', 'B-4',
    'B-best', 'C-run', 'C-X', 'C-Y', 'C-pref', 'last', 'review']);
  const b2 = steps.find(s => s.id === 'B-2'), cx = steps.find(s => s.id === 'C-X');
  assert.equal(b2.title, 'Part B · Sample 2');
  assert.equal(b2.sub, 'Track 2, then track 3. Judge this sample on its own.');
  assert.equal(b2.playLabel, 'Track 2 → track 3');
  assert.equal(cx.sub, 'Track 4, then track 2. Judge this sample on its own.');
  assert.equal(steps.find(s => s.id === 'A-track1').sub, 'Alison Krauss · female vocal. Rate the loudspeaker as it is.');
  assert.match(steps.find(s => s.id === 'B-intro').lines[0], /You will hear four samples\. Each one is <b>track 2, then track 3<\/b>\./);
});

test('System D: which pages a listener sees', () => {
  const steps = buildSteps(SYSD);
  assert.equal(visible(steps, { mode: 'group' }).length, 18);
  assert.ok(!visible(steps, { mode: 'group', C_run: 'no' }).some(id => /^C-[XYp]/.test(id)));
  const solo = visible(steps, { mode: 'solo', ...soloRunAnswers(SYSD, false) });
  assert.deepEqual(solo, ['intro', 'B-intro', 'B-1', 'B-2', 'B-3', 'B-4', 'B-best', 'last', 'review']);
  assert.deepEqual(soloRunAnswers(SYSD, true), { A_run: 'yes', C_run: 'no' });
  assert.ok(visible(steps, { mode: 'solo', ...soloRunAnswers(SYSD, true) }).includes('A-track4'));
});

test('the public plan never tells the phone what a blind part varies', () => {
  const t = JSON.stringify(SYSD);
  for (const w of ['orders', 'conditions', 'woofer', '-11.6', 'Rp', 'R3', 'design_label', 'history', 'System D']) assert.ok(!t.includes(w), w);
  assert.match(SYSD.test.id, /^[0-9a-z]+$/);
  assert.equal(SYSD.tune.out1.label, 'Woofer level');
  assert.equal(XO.tune, null);
});

test('Crossover demo: pages from its own plan, no solo', () => {
  const steps = buildSteps(XO);
  assert.deepEqual(steps.map(s => s.id), ['intro', 'A-voice', 'A-band', 'B-1', 'B-2', 'B-pref', 'C-1', 'C-2', 'C-3', 'C-best', 'last', 'review']);
  assert.equal(XO.sessions.solo, false);
  assert.equal(steps.find(s => s.id === 'C-2').commentKey, 'C_comment_sample2');
  assert.deepEqual(steps.find(s => s.id === 'B-pref').labels, ['Sample 1', 'Sample 2', 'No difference']);
  assert.ok(minutes(XO) >= 5 && minutes(SYSD) > minutes(XO));
});
