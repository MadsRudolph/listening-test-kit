// The pages of the phone form, built from the public plan (GET /api/plan). Pure data and small functions, so
// it runs the same in the browser and in tests (node). index.html renders each step by its `kind`:
//   intro · rate (one track, rated as it is) · text (free text) · blind-intro · sample (one blind sample)
//   choice (pick one) · review
// `skip(answers)` hides a step: parts a solo listener skips, optional parts that are not run.

const NUMBER = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten'];
export const numberWord = n => NUMBER[n] || String(n);
const cap = s => (s ? s[0].toUpperCase() + s.slice(1) : s);
const low = s => (s ? s[0].toLowerCase() + s.slice(1) : s);

/** "Track 2, then track 3" from track indices. */
export function playSentence(plan, play) {
  return play.map((t, i) => (i ? low(plan.tracks[t].name) : plan.tracks[t].name)).join(', then ');
}
/** "Track 2 → track 3" (what the solo box says is playing). */
export function playArrow(plan, play) {
  return play.map((t, i) => (i ? low(plan.tracks[t].name) : plan.tracks[t].name)).join(' → ');
}
/** What a listener calls a sample: "sample3" -> "3", "X" -> "X". */
export const sampleName = sid => (/^sample\d+$/.test(sid) ? sid.slice(6) : sid);

/** Can a solo listener run this part? Rate parts: unless "solo": false. Blind parts: only when automated. */
export const soloRuns = p => (p.kind === 'rate' ? p.solo !== false : p.solo === true);

export function buildSteps(plan) {
  const isSolo = a => a.mode === 'solo';
  const steps = [{ id: 'intro', where: 'Start', kind: 'intro' }];
  for (const p of plan.parts) {
    const soloOut = a => isSolo(a) && !soloRuns(p);
    if (p.kind === 'rate') {
      // a solo listener may leave out a rate part (the panel's "Include Part A"); the run key says so
      const skip = a => soloOut(a) || (isSolo(a) && !!p.run_key && a[p.run_key] === 'no');
      p.items.forEach((it, i) => {
        const t = plan.tracks[it.track];
        steps.push({ id: `${p.id}-${it.id}`, where: `Part ${p.id} · ${i + 1}/${p.items.length}`, kind: 'rate', part: p.id, item: it.id,
          play: `${p.id}${i + 1}`, playLabel: t.name, title: `Part ${p.id} · ${t.name}`,
          sub: [t.about ? cap(t.about) + '.' : '', p.intro || ''].filter(Boolean).join(' '), questions: p.questions, skip });
      });
      if (p.note_key) steps.push({ id: `${p.id}-note`, where: `Part ${p.id}`, kind: 'text', head: `Part ${p.id}`, key: p.note_key,
        q: 'Anything that stood out?', hint: 'A sound that seemed wrong, too loud or missing. Optional.', skip });
      continue;
    }
    const n = p.sample_ids.length, notRun = a => !!p.run_key && a[p.run_key] === 'no';
    const skip = a => soloOut(a) || notRun(a);
    if (p.run_key) steps.push({ id: `${p.id}-run`, where: `Part ${p.id}`, kind: 'choice', head: `Part ${p.id}`, key: p.run_key,
      q: `Is Part ${p.id} being run for you?`, values: ['yes', 'no'], labels: ['Yes', 'No, skip it'], hint: 'The test leader will tell you.',
      skip: a => isSolo(a) });
    if (p.intro) steps.push({ id: `${p.id}-intro`, where: `Part ${p.id}`, kind: 'blind-intro', part: p.id, skip,
      head: `Part ${p.id} · compare ${numberWord(n)} samples`,
      lines: [`You will hear ${numberWord(n)} samples. Each one is <b>${playSentence(plan, p.play).replace(/^./, c => c.toLowerCase())}</b>.`, p.intro] });
    p.sample_ids.forEach((sid, i) => steps.push({ id: `${p.id}-${sampleName(sid)}`, where: `Part ${p.id} · ${i + 1}/${n}`, kind: 'sample',
      part: p.id, item: sid, play: `${p.id}${i + 1}`, playLabel: playArrow(plan, p.play), title: `Part ${p.id} · Sample ${sampleName(sid)}`,
      sub: `${playSentence(plan, p.play)}. Judge this sample on its own.`, questions: p.questions,
      commentKey: p.comment ? `${p.id}_comment_${sid}` : null, skip }));
    if (p.final === 'best') steps.push({ id: `${p.id}-best`, where: `Part ${p.id}`, kind: 'choice', head: `Part ${p.id}`, key: p.final_key,
      q: 'Which sample did you like best?', values: p.final_values,
      labels: p.final_values.map(v => (v === 'no difference' ? 'No difference' : `Sample ${v}`)), skip });
    if (p.final === 'preference') steps.push({ id: `${p.id}-pref`, where: `Part ${p.id}`, kind: 'choice', head: `Part ${p.id}`, key: p.final_key,
      q: 'Which did you prefer?', values: p.final_values,
      labels: p.final_values.map(v => (v === 'no difference' ? 'No difference' : `Sample ${sampleName(v)}`)), skip });
  }
  for (const q of plan.closing_questions) steps.push({ id: q.key === 'last_change' ? 'last' : q.key, where: 'Last question', kind: 'text',
    head: 'Last question', key: q.key, q: q.title, hint: q.hint || '' });
  steps.push({ id: 'review', where: 'Send', kind: 'review', submit: true });
  return steps;
}

/** What a solo listener's connect sets: parts the round leaves out are marked as not run. */
export function soloRunAnswers(plan, partA) {
  const out = {};
  for (const p of plan.parts) if (p.run_key) out[p.run_key] = p.kind === 'rate' ? (partA ? 'yes' : 'no') : (soloRuns(p) ? 'yes' : 'no');
  return out;
}

/** About how long the test takes, in whole minutes rounded to 5: the excerpts plus the rating time. */
export function minutes(plan, solo = false) {
  let s = 0;
  for (const p of plan.parts) {
    if (solo && !soloRuns(p)) continue;
    const plays = p.kind === 'rate' ? p.items.map(i => [i.track]) : Array(p.sample_ids.length).fill(p.play);
    for (const play of plays) s += play.reduce((t, k) => t + (plan.tracks[k].length || 0), 0) + (play.length - 1) * plan.gap + plan.rating_seconds;
  }
  return Math.max(5, Math.round(s / 60 / 5) * 5 + 5);       // +5 for the start page, settings and the last questions
}
