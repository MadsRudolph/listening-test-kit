"""Printable paper sheets from the test definition.

    python3 -m kit sheets test.json -o sheets/      # questionnaire.html and operator-sheet.html; open, then print (A4)

questionnaire.html   the listener's paper backup of the phone form: the same questions and scales, boxes to tick.
                     Like the phone form it never shows the conditions or the orders.
operator-sheet.html  for the operator only: the design, the setup checklist, what to set in each part, and the full
                     table of hidden orders (session n uses row ((n - 1) mod rows) + 1).
"""
import html
import math
from pathlib import Path

from .definition import part

CSS = """
@page { size: A4; margin: 14mm 14mm 16mm; }
* { box-sizing: border-box; }
body { font: 10.5pt/1.35 system-ui, -apple-system, "Segoe UI", sans-serif; color: #111; margin: 0; }
main { max-width: 182mm; margin: 0 auto; padding: 8mm 0; }
h1 { font-size: 17pt; margin: 0 0 2mm; } h2 { font-size: 12.5pt; margin: 6mm 0 2mm; break-after: avoid; }
h3 { font-size: 11pt; margin: 4mm 0 1.5mm; break-after: avoid; }
.sub { color: #555; margin: 0 0 3mm; }
.fill { display: inline-block; min-width: 28mm; border-bottom: 1px solid #111; height: 5mm; vertical-align: bottom; }
.box { display: inline-block; width: 4mm; height: 4mm; border: 1px solid #111; margin-right: 1.5mm; vertical-align: -0.6mm; }
.opts span { margin-right: 6mm; white-space: nowrap; }
table { border-collapse: collapse; width: 100%; margin: 1mm 0 3mm; break-inside: avoid; }
th, td { border: 1px solid #999; padding: 1.2mm 1.6mm; text-align: center; vertical-align: middle; }
th { background: #f0f0f0; font-weight: 600; } td.q, th.q { text-align: left; }
.scale { margin: 0 0 1.2mm; } .scale td { width: 8mm; padding: 0.8mm 0.6mm; font-size: 8pt; line-height: 1.15; }
.scale td .box { display: block; margin: 0 auto 0.6mm; } .scale td.q { width: auto; font-size: 9.5pt; padding: 0.8mm 1.6mm; }
.ends { display: flex; justify-content: space-between; font-size: 8.5pt; color: #555; }
.block { break-inside: avoid; border: 1px solid #ccc; border-radius: 2mm; padding: 1.5mm 2.5mm; margin: 1.5mm 0 2.5mm; }
.block h3 { margin: 0.5mm 0 1.2mm; }
.lines { border-bottom: 1px solid #999; height: 7mm; } .note { font-size: 9pt; color: #555; }
.page { break-before: page; } .secret { border: 2px solid #b00; padding: 2mm 3mm; color: #b00; font-weight: 600; margin: 2mm 0; }
ul.check { list-style: none; padding: 0; } ul.check li { margin: 1.5mm 0; } ul.check .how { color: #555; font-size: 9pt; margin-left: 6mm; }
@media screen { body { background: #ddd; } main { background: #fff; padding: 12mm 14mm; margin: 6mm auto; box-shadow: 0 1px 6px #0003; } }
"""

esc = lambda s: html.escape(str(s if s is not None else ''))


def _doc(title, body):
    return f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{esc(title)}</title><style>{CSS}</style></head><body><main>{body}</main></body></html>\n'


def _scale(plan, q):
    """A question as a row of boxes under its labels."""
    spec = plan['questions'][q]
    sc = spec['scale']
    cells = ''.join(f'<td><span class="box"></span>{esc(l)}</td>' for l in sc['labels'])
    ends = f'<br><span class="note">{esc(sc.get("lo", ""))} … {esc(sc.get("hi", ""))}</span>' if sc.get('lo') else ''
    return f'<table class="scale"><tr><td class="q"><b>{esc(spec["title"])}</b>{ends}</td>{cells}</tr></table>'


def _choice(title, labels):
    return f'<p><b>{esc(title)}</b><br><span class="opts">' + ''.join(f'<span><span class="box"></span>{esc(l)}</span>' for l in labels) + '</span></p>'


def _play(plan, play):
    names = [plan['tracks'][t]['name'] for t in play]
    return ', then '.join([names[0]] + [n[0].lower() + n[1:] for n in names[1:]])


def questionnaire(plan):
    t, s = plan['test'], plan['sessions']
    # The listener's sheet never shows the test's title: it could say what is being varied.
    b = ['<h1>Loudspeaker listening test</h1>',
         f'<p class="sub">{esc(" · ".join(x for x in (t.get("course"), t.get("room")) if x))}</p>',
         f'<p>Session <span class="fill"></span> &nbsp; Seat: <span class="opts">'
         + ''.join(f'<span><span class="box"></span>{esc(x["label"])}</span>' for x in s['seats']) + '</span></p>']
    for q in plan['listener_questions']:
        b.append(_choice(q['title'], q['labels']))
        if q.get('follow_up'):
            b.append(f'<p class="note">If {esc(q["follow_up"]["when"])}: {esc(q["follow_up"]["title"])} <span class="fill" style="min-width:90mm"></span></p>')
    b.append('<p class="note">Stay in your seat and face the loudspeaker. You do not know which settings are used. Rate what you hear; '
             'if unsure, make your best guess. <b>Amount</b>: the middle is just right. <b>1–5</b>: 5 is best. <b>Overall 0–10</b>: 10 is as good as you can imagine.</p>')
    for p in plan['parts']:
        if not p['enabled'] or not p['questions']:
            continue
        b.append(f'<h2>Part {esc(p["id"])}</h2>')
        if p.get('optional'):
            b.append(_choice(f'Is Part {p["id"]} being run for you? (the test leader tells you)', ['Yes', 'No, skip it']))
        if p['kind'] == 'rate':
            if p.get('intro'):
                b.append(f'<p class="sub">{esc(p["intro"])}</p>')
            for it in p['items']:
                tr = plan['tracks'][it['track']]
                b.append(f'<div class="block"><h3>{esc(tr["name"])}{" · " + esc(tr["about"]) if tr.get("about") else ""}</h3>'
                         + ''.join(_scale(plan, q) for q in p['questions']) + '</div>')
            if p.get('note_key'):
                b.append('<p><b>Anything that stood out?</b> <span class="note">optional</span></p><div class="lines"></div><div class="lines"></div>')
            continue
        n = len(p['sample_ids'])
        b.append(f'<p class="sub">{n} samples. Each one is {esc(_play(plan, p["play"]).lower())}. Judge each sample on its own.'
                 + (f' {esc(p["intro"])}' if p.get('intro') else '') + '</p>')
        for sid in p['sample_ids']:
            name = sid[6:] if sid.startswith('sample') else sid
            b.append(f'<div class="block"><h3>Sample {esc(name)}</h3>' + ''.join(_scale(plan, q) for q in p['questions'])
                     + ('<p class="note">Comment (optional):</p><div class="lines"></div>' if p.get('comment') else '') + '</div>')
        names = [x[6:] if x.startswith('sample') else x for x in p['sample_ids']]
        if p['final'] == 'best':
            b.append(_choice('Which sample did you like best?', [f'Sample {x}' for x in names] + ['No difference']))
        elif p['final'] == 'preference':
            b.append(_choice('Which did you prefer?', [f'Sample {x}' for x in names] + ['No difference']))
    for q in plan['closing_questions']:
        b.append(f'<h2>Last question</h2><p><b>{esc(q["title"])}</b> <span class="note">{esc(q.get("hint", ""))}</span></p>'
                 '<div class="lines"></div><div class="lines"></div><div class="lines"></div>')
    b.append('<p class="sub" style="margin-top:6mm">Thank you for listening!</p>')
    return _doc('Loudspeaker listening test · questionnaire', ''.join(b))


def _val(plan, k, v):
    st = plan['settings'].get(k, {})
    if st.get('unit') and isinstance(v, (int, float)):
        return f'{v:+g} {st["unit"]}' if st['unit'] == 'dB' and v > 0 else f'{v:g} {st["unit"]}'
    return str(v)


def _label(plan, k):
    return plan['settings'].get(k, {}).get('label', k)


def operator_sheet(plan):
    t, s = plan['test'], plan['sessions']
    blind = [p for p in plan['parts'] if p['kind'] == 'blind']
    b = [f'<h1>{esc(t["title"])} · operator sheet</h1>',
         f'<p class="sub">{esc(" · ".join(x for x in (t.get("group"), t.get("course"), t.get("room")) if x))}</p>',
         '<div class="secret">For the operator only. Never take this sheet into the listening room.</div>',
         '<h2>The design</h2><table><tr><th class="q">setting</th><th class="q">design value</th><th class="q">where</th><th>set by</th></tr>'
         + ''.join(f'<tr><td class="q">{esc(_label(plan, k))}</td><td class="q">{esc(_val(plan, k, v))}</td>'
                   f'<td class="q">{esc(plan["settings"].get(k, {}).get("hint", ""))}</td><td>{"MiniDSP" if k in plan["automated"] else "hand"}</td></tr>'
                   for k, v in plan['design'].items()) + '</table>']
    if plan.get('setup'):
        b.append('<h2>Before the first session</h2><ul class="check">' + ''.join(
            f'<li><span class="box"></span><b>{esc(c["what"])}</b><div class="how">{c.get("how", "")}</div></li>' for c in plan['setup']) + '</ul>')
    b.append(f'<h2>The parts</h2><p class="sub">Seats: {esc(", ".join(x["label"] + (" (" + x["note"] + ")" if x.get("note") else "") for x in s["seats"]))}. '
             f'{s.get("rating_seconds", 40)} s rating time after each excerpt.</p>')
    for p in plan['parts']:
        if p['kind'] == 'rate':
            b.append(f'<h3>{esc(p.get("title") or "Part " + p["id"])} · the design</h3><p>Plays '
                     + esc(', '.join(plan['tracks'][i['track']]['name'] for i in p['items'])) + ', one at a time, at the design.</p>')
            continue
        state = '' if p['enabled'] else ' (off by default; switch it on in the panel)'
        b.append(f'<h3>{esc(p.get("title") or "Part " + p["id"])}{esc(state)}</h3><p>Every sample plays {esc(_play(plan, p["play"]).lower())}.'
                 + (f' {esc(p["operator_note"].replace("{value}", "the right value"))}' if p.get('operator_note') else '') + '</p>')
        b.append('<table><tr><th>condition</th><th class="q">meaning</th><th class="q">set</th></tr>' + ''.join(
            f'<tr><td>{esc(c)}</td><td class="q">{esc(v["label"])}</td><td class="q">'
            + esc('; '.join(f'{_label(plan, k)} {_val(plan, k, x)}' + (' (MiniDSP)' if k in plan['automated'] else '') for k, x in v['changes'].items()) or 'the design')
            + '</td></tr>' for c, v in p['conditions'].items()) + '</table>')
    if blind:
        rows = 1                                  # least common multiple: every part's pattern repeats within the table
        for p in blind:
            rows = rows * len(p['orders']) // math.gcd(rows, len(p['orders']))
        head = ''.join(f'<th>{esc(p["id"])} {esc(sid[6:] if sid.startswith("sample") else sid)}</th>' for p in blind for sid in p['sample_ids'])
        body = ''.join('<tr><td>' + str(r) + '</td>' + ''.join(f'<td>{esc(c)}</td>' for p in blind for c in p['orders'][(r - 1) % len(p['orders'])]) + '</tr>'
                       for r in range(1, rows + 1))
        solo = plan['sessions'].get('solo') and any(p['solo'] is True for p in blind)
        b.append(f'<h2 class="page">The hidden orders</h2><p class="sub">Session n uses row ((n − 1) mod {rows}) + 1: session 1 → row 1, '
                 f'session {rows + 1} → row 1 again.{" Solo rounds get their own random order from the server." if solo else ""}</p>'
                 f'<table><tr><th>row</th>{head}</tr>{body}</table>')
        b.append('<h2>Session log</h2><table><tr><th>session</th><th>row</th><th>date, time</th><th class="q">listeners (seats)</th><th class="q">notes: anything that went wrong</th></tr>'
                 + ''.join('<tr><td style="height:9mm"></td><td></td><td></td><td></td><td></td></tr>' for _ in range(10)) + '</table>')
    return _doc(f'{t["title"]} · operator sheet', ''.join(b))


def write_sheets(plan, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'questionnaire.html').write_text(questionnaire(plan), encoding='utf-8')
    (out / 'operator-sheet.html').write_text(operator_sheet(plan), encoding='utf-8')
    return [out / 'questionnaire.html', out / 'operator-sheet.html']
