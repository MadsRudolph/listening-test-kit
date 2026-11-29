// The control panel's session script (control-panel/panel_steps.js), built from the plan, against the frozen
// System D panel (tests/legacy/panel_v0.html): for every session and switch, the same steps must play the same
// tracks with the same voice cue, send the same MiniDSP gains and ask for the same changes. Wording may differ.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { test } from 'node:test';
import vm from 'node:vm';
import { PYTHON, ROOT } from './harness.mjs';

const { execFileSync } = await import('node:child_process');
const build = def => JSON.parse(execFileSync(PYTHON, ['-m', 'kit', 'build', def], { cwd: ROOT }).toString());
const SYSD = build('examples/system-d/test.json'), XO = build('examples/crossover-demo/test.json');

const mod = { exports: {} };
vm.runInNewContext(readFileSync(join(ROOT, 'control-panel/panel_steps.js'), 'utf8'), { module: mod, globalThis: {} });
const plain = x => JSON.parse(JSON.stringify(x));             // values out of a vm sandbox, as plain data
const P = Object.fromEntries(Object.entries(mod.exports).map(([k, f]) => [k, (...a) => plain(f(...a))]));

// The old panel's step code, run as it was, with the old page's helper rules.
const old = (() => {
  const src = readFileSync(join(ROOT, 'tests/legacy/panel_v0.html'), 'utf8');
  const block = src.match(/(const B_ORDER[\s\S]*?)\nfunction renderSteps/)[1];
  const ctx = { S: null };
  vm.runInNewContext(block + `
    const dspHandles = x => !!(S?.minidsp_auto && x && x.set && x.set.k === 'Out 1');
    const needsSet = x => !!(x && x.play && x.set && x.set.change);
    const needsManualSet = x => needsSet(x) && !dspHandles(x);
    const autoPlayable = x => !!(x && x.play && x.g !== 'D');
    this.run = (s, n) => { S = s; return steps(n).map(x => ({ ...x, manual: needsManualSet(x), autoPlay: autoPlayable(x) })); };`, ctx);
  return (S, n) => plain(ctx.run(S, n));
})();
const needsManual = (S, x) => !!(x && x.play && x.set && x.set.change) && !(S.minidsp_auto && x.set.auto);

test('System D: every session plays, sets and asks exactly as the frozen panel', () => {
  const texts = new Set();
  for (const minidsp_auto of [false, true]) for (const part_d of [false, true]) for (let n = 1; n <= 12; n++) {
    const S = { minidsp_auto, part_d }, a = old(S, n), b = P.steps(SYSD, n, S);
    const where = `session ${n}, auto ${minidsp_auto}, Part D ${part_d}`;
    assert.deepEqual(b.map(x => x.t), a.map(x => x.t), where);
    a.forEach((x, i) => {
      const y = b[i], at = `${where}, ${x.t}`;
      assert.equal(y.g, x.g, at); assert.equal(y.chip, x.chip, at);
      assert.deepEqual(y.play, x.play, at); assert.equal(y.cue, x.cue, at); assert.equal(!!y.endCue, !!x.endCue, at);
      assert.deepEqual(y.dsp, x.dsp, at);
      assert.equal(!!y.set.design, !!x.set.design, at); assert.equal(!!y.set.change, !!x.set.change, at);
      assert.equal(y.set.badge?.slice(0, 3), x.set.badge?.slice(0, 3), at);           // 'plug' was the badge for 'plugged'
      assert.equal(needsManual(S, y), x.manual, `${at}: ✓ Set done`);
      assert.equal(!!(y.play && !y.noAuto), x.autoPlay, `${at}: auto-run`);
      if (x.g === 'B' || x.g === 'C') assert.equal(y.set.v, x.set.v, at);          // the value to set (−11.6 dB, 3.3 Ω)
      for (const f of ['note', 'none', 'after']) {
        const o = x.set[f] ?? x[f], nw = y.set[f] ?? y[f];
        if (f !== 'after' && o !== nw) texts.add(`${x.t} · ${f}\n  old: ${o}\n  new: ${nw}`);
      }
    });
  }
  for (const t of texts) console.log('wording changed:\n' + t);
});

test('System D: header row, order table, quick-play buttons and solo names', () => {
  assert.equal(P.rowInfo(SYSD, 3, {}), 'Row 3 · B D H L D · C R8 R3');
  assert.equal(P.rowInfo(SYSD, 2, { extra_parts: ['D'] }), 'Row 2 · B H D L D · C R3 R8 · D P O');
  const t = P.orderTable(SYSD, {});
  assert.deepEqual(t.head, ['B1', 'B2', 'B3', 'B4', 'C X', 'C Y']);
  assert.deepEqual(t.body[1].cells, ['H', 'D', 'L', 'D', 'R3', 'R8']);
  assert.ok(t.legend.includes('L = Woofer level −11.6 dB'));
  assert.deepEqual(P.samplePlays(SYSD, {}).map(x => x.text), ['Part B sample · 2 → 3', 'Part C sample · 4 → 2']);
  assert.equal(P.itemNames(SYSD).B3, 'Part B · sample 3');
});

test('the panel order table is right for every session when parts have different row counts', () => {
  const p = JSON.parse(JSON.stringify(XO));
  const b = p.parts.find(x => x.id === 'B');
  b.orders = [['LR4', 'BW2'], ['BW2', 'LR4'], ['LR4', 'LR4'], ['BW2', 'BW2']];   // 4 rows; Part C has 6
  const t = P.orderTable(p, {});
  assert.equal(t.rows, 12);
  for (let n = 1; n <= 36; n++) {
    const want = [...b.orders[(n - 1) % 4], ...p.parts.find(x => x.id === 'C').orders[(n - 1) % 6]];
    assert.deepEqual(t.body[(n - 1) % t.rows].cells, want, `session ${n}`);
  }
});

test('Crossover demo: everything by hand, no MiniDSP gains', () => {
  const st = P.steps(XO, 4, { minidsp_auto: true });
  assert.ok(st.every(x => x.dsp === null));
  const b = st.filter(x => x.g === 'B' && x.play), c = st.filter(x => x.g === 'C' && x.play);
  assert.equal(b.length, 2); assert.equal(c.length, 3);
  assert.ok([...b, ...c].every(x => x.set.change && !x.set.auto && needsManual({ minidsp_auto: true }, x)));
  assert.match(c[0].set.note, /^Set Tweeter level to [+−]?\d+ dB \(DSP output gain\)\. If it is already/);
  assert.deepEqual(c.map(x => x.chip).sort(), ['T0', 'Tm2', 'Tp2']);
  assert.deepEqual(c.map(x => x.set.badge), XO.parts.find(p => p.id === 'C').orders[3]);
  assert.equal(st.at(-1).after, `Collect the sheets. Grey line on page 2: session 4, Part B ${XO.parts[1].orders[1].join(' ')}, Part C ${XO.parts[2].orders[3].join(' ')}. Then Next session.`);
});
