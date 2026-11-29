// The operator's script for one session, built from the plan (GET /api/plan). Pure functions: the panel page
// loads this file as a script (window.PanelSteps) and the tests load it in Node.
//
// A step: { g (group: 'Prep', a part id, 'End'), chip, t (title), set, dsp, play, cue, after, ... }
//   set:  { design: true, note }                   the design, listed in full
//         { none: 'text', badge?, note? }           nothing to change
//         { k, v, badge?, note, change: true, auto?, small? }   change setting k to v (auto: the MiniDSP does it)
//   dsp:  { output1, output2 } the MiniDSP gains this step needs (null without automation)
(function (root) {
  'use strict';
  const NUMBER = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten'];
  const word = n => NUMBER[n] || String(n);
  const sampleName = sid => (/^sample\d+$/.test(sid) ? sid.slice(6) : sid);
  const fmtNum = (v, plus) => (v === 0 ? '0' : (v < 0 ? '−' : plus ? '+' : '') + String(Math.abs(v)));

  /** "−11.6 dB", "8.2 Ω": a setting's value as the operator reads it. */
  function valueText(plan, k, v) {
    const st = plan.settings[k] || {};
    return typeof v === 'number' ? `${fmtNum(v, st.unit === 'dB')}${st.unit ? ' ' + st.unit : ''}` : String(v);
  }
  const label = (plan, k) => (plan.settings[k] || {}).label || k;
  const outputs = plan => ((plan.automation || {}).minidsp_2x4hd || {}).outputs || {};
  const automated = (plan, k) => k in outputs(plan);
  /** {output1, output2} for a full set of settings, or null when the test has no MiniDSP automation. */
  function gains(plan, settings) {
    const o = outputs(plan), at = i => Object.keys(o).find(k => o[k] === i);
    if (!Object.keys(o).length) return null;
    const g = i => (at(i) ? Number(settings[at(i)]) : null);
    return { output1: g(0), output2: g(1) };
  }
  const row = (p, n) => ((n - 1) % p.orders.length) + 1;
  /** The blind parts that run in a session: the enabled ones, plus switched-off ones the operator turned on. */
  function blindParts(plan, S) {
    const extra = new Set([...(S && S.extra_parts) || [], ...(S && S.part_d ? ['D'] : [])]);
    return plan.parts.filter(p => p.kind === 'blind' && (p.enabled || extra.has(p.id)));
  }
  const runningParts = (plan, S) => plan.parts.filter(p => (p.kind === 'rate' && p.enabled) || blindParts(plan, S).includes(p));
  /** The settings a blind part varies (where its conditions differ). */
  function varied(p) {
    const cs = Object.values(p.conditions), keys = Object.keys(cs[0].settings);
    return keys.filter(k => cs.some(c => c.settings[k] !== cs[0].settings[k]));
  }
  function chipOf(p, j, c) {
    const sid = p.sample_ids[j];
    if (!/^sample\d+$/.test(sid)) return sid;
    return c.length <= 3 ? c : c[0].toUpperCase();
  }

  function steps(plan, n, S) {
    const R = plan.sessions.rating_seconds || 40;
    const DESIGN = gains(plan, plan.design);
    const parts = runningParts(plan, S);
    const firstRate = parts.find(p => p.kind === 'rate');
    const designList = Object.keys(plan.design).filter(k => !automated(plan, k) || Object.keys(outputs(plan)).length)
      .map(k => `${label(plan, k)} ${valueText(plan, k, plan.design[k])}`);
    const seats = plan.sessions.seats.map(s => s.label + (s.note ? ` (${s.note})` : '')).join(', ');
    const s = [{ g: 'Prep', chip: '·', t: 'Before the session', set: { design: true, note: `${designList.join(', ')}. These are the design settings${firstRate ? ` for Part ${firstRate.id}` : ''}.` },
      dsp: DESIGN, play: null,
      after: `Seat ${word(plan.sessions.seats.length)} listener${plan.sessions.seats.length === 1 ? '' : 's'}: ${seats}. Each writes session ${n} and their seat on the sheet or phone form. No talking, no reactions, don't look at each other's answers.` }];
    let cur = { ...plan.design };                                     // the settings in force while the script runs
    parts.forEach((p, pi) => {
      const next = parts[pi + 1];
      if (p.kind === 'rate') {
        p.items.forEach((it, k) => s.push({ g: p.id, chip: `${p.id}${k + 1}`, t: `Part ${p.id} · ${plan.tracks[it.track].name}`,
          set: k === 0 ? { design: true, note: 'Check it is the design, nothing else.' } : { none: 'The design settings stay' },
          dsp: DESIGN, play: [it.track], cue: `${p.id.toLowerCase()}${k + 1}`, part: p.id,
          after: `The voice asks for the rating, then ${R} s rating time. Auto continues by itself; without Auto, press Next.` }));
        cur = { ...plan.design };
        return;
      }
      const keys = varied(p), k0 = keys[0], auto = keys.every(k => automated(plan, k));
      const show = st => keys.map(k => valueText(plan, k, st[k])).join(' · ');
      const order = p.orders[row(p, n) - 1];
      order.forEach((c, j) => {
        const cond = p.conditions[c], same = keys.every(k => cond.settings[k] === cur[k]);
        const sid = p.sample_ids[j], hint = (plan.settings[k0] || {}).hint;
        let set;
        if (auto) set = same ? { none: `${label(plan, k0)} stays at ${show(cond.settings)}`, badge: c, note: `Condition ${c}, ${cond.label}.` }
          : { k: label(plan, k0), v: show(cond.settings), badge: c, change: true, auto: true,
              note: `Condition ${c}, ${cond.label}.${hint ? ` ${hint[0].toUpperCase() + hint.slice(1)}, now at ${show(cur)}.` : ` Now at ${show(cur)}.`}` };
        else {                       // by hand: always shown, so the operator's routine is the same for every sample
          const v = show(cond.settings);
          set = { k: label(plan, k0), v, badge: c, change: true, small: v.length > 9,
            note: p.operator_note ? p.operator_note.replaceAll('{value}', v) : `Set ${label(plan, k0)} to ${v}${hint ? ` (${hint})` : ''}. If it is already ${v}, leave it.` };
        }
        s.push({ g: p.id, chip: chipOf(p, j, c), t: `Part ${p.id} · Sample ${sampleName(sid)}`, set, dsp: gains(plan, cond.settings),
          play: [...p.play], cue: `${p.id.toLowerCase()}${sampleName(sid).toLowerCase()}`, part: p.id, autoPart: auto, noAuto: p.auto === false,
          after: p.questions.length
            ? `The voice asks for the rating${/^sample/.test(sid) ? '' : ` of ${sampleName(sid)}`}, then ${R} s rating time. ${auto ? `Set the next ${label(plan, k0)} during it and click ✓ Set done.` : `Set the next sample's ${label(plan, k0)} during it and click ✓ Set done.`}`
            : 'Wait for the rating (this part is not on the questionnaire: write it on the back of the sheet), then Next.' });
        cur = { ...cond.settings };
      });
      const back = keys.every(k => cur[k] === plan.design[k]);
      s.push({ g: p.id, chip: 'undo', t: `After Part ${p.id}`, part: p.id,
        set: back ? { none: `${label(plan, k0)} is already ${show(plan.design)}` }
          : { k: label(plan, k0), v: show(plan.design), note: 'Back to the design.', change: true, auto, small: show(plan.design).length > 9 },
        dsp: DESIGN, play: null, after: next ? `Then Next for Part ${next.id}.` : 'Then Next.' });
      cur = { ...plan.design };
    });
    const summary = blindParts(plan, S).map(p => {
      const o = p.orders[row(p, n) - 1];
      return /^sample\d+$/.test(p.sample_ids[0]) ? `Part ${p.id} ${o.join(' ')}` : `Part ${p.id} ${p.sample_ids.map((x, i) => `${x} = ${o[i]}`).join(', ')}`;
    }).join(', ');
    s.push({ g: 'End', chip: 'end', t: 'Finish', set: { design: true, note: 'Check the design is back before the next session.' }, dsp: DESIGN, play: null, endCue: true,
      after: `Collect the sheets. Grey line on page 2: session ${n}${summary ? ', ' + summary : ''}. Then Next session.` });
    return s;
  }

  /** "Row 3 · B D H L D · C R8 R3" for the header. */
  function rowInfo(plan, n, S) {
    const bs = blindParts(plan, S);
    if (!bs.length) return '';
    return `Row ${row(bs[0], n)} · ` + bs.map(p => `${p.id} ${p.orders[row(p, n) - 1].map(c => (c.length > 3 ? c[0].toUpperCase() : c)).join(' ')}`).join(' · ');
  }
  /** The full order table for the operator: one row per order row, one column per sample. */
  function orderTable(plan, S) {
    // As many rows as it takes for every part's pattern to repeat (least common multiple), so table row
    // ((n - 1) mod rows) + 1 is right for every part even when the parts have different numbers of rows.
    const gcd = (a, b) => (b ? gcd(b, a % b) : a);
    const bs = blindParts(plan, S), rows = bs.reduce((m, p) => (m * p.orders.length) / gcd(m, p.orders.length), 1);
    const head = bs.flatMap(p => p.sample_ids.map(sid => `${p.id}${/^sample/.test(sid) ? sampleName(sid) : ' ' + sid}`));
    const body = [];
    for (let r = 1; r <= rows; r++) body.push({ r, cells: bs.flatMap(p => p.orders[(r - 1) % p.orders.length]) });
    const legend = bs.flatMap(p => Object.entries(p.conditions).map(([c, v]) => {
      const keys = varied(p);
      return `${c} = ${keys.map(k => `${label(plan, k)} ${valueText(plan, k, v.settings[k])}`).join(', ')}${v.design ? ' (design)' : ''}`;
    }));
    return { head, body, rows, legend };
  }
  /** "Part B sample · 2 → 3": one quick-play button per blind part (the Tracks view). */
  const samplePlays = (plan, S) => blindParts(plan, S).map(p => ({ id: p.id, play: [...p.play],
    text: `Part ${p.id} sample · ${p.play.map(t => t + 1).join(' → ')}` }));
  /** What the solo history calls an item. */
  function itemNames(plan) {
    const out = { gain: 'Tune · gain set by hand' };
    for (const p of plan.parts) {
      if (p.kind === 'rate') p.items.forEach((_, k) => { out[`${p.id}${k + 1}`] = `Part ${p.id} · track ${k + 1}`; });
      else p.sample_ids.forEach((sid, k) => { out[`${p.id}${k + 1}`] = `Part ${p.id} · sample ${sampleName(sid)}`; });
    }
    plan.tracks.forEach((_, k) => { out[`T${k + 1}`] = `Tune · track ${k + 1}`; });
    return out;
  }
  const api = { steps, rowInfo, orderTable, samplePlays, itemNames, gains, valueText, label, blindParts, varied };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.PanelSteps = api;
})(typeof window !== 'undefined' ? window : globalThis);
