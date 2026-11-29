"""Analyse a listening test: numbers, figures and a one-page report from the results CSV.

    python3 -m kit analyze <test.json> <results.csv> [-o out/] [--date 2026-11-26]

The CSV is the server's /results.csv export (one row per answer, hidden conditions already filled in). Every
label, scale and axis comes from the test definition, so the same command works for any test. Writes
numbers.txt, fig_*.png and report.html (self-contained: the figures are embedded) into the output folder.
Needs matplotlib (only this command does).

What it reports, per part:
  rate parts   mean (sd, n) per question per track and over all tracks; by seat
  blind parts  mean (sd, n) per question per condition; how often each condition was chosen; for every
               condition the mean paired difference to the design condition, per listener, with a 95 %
               confidence interval; the repeat check when a condition is played twice
  several days a comparison table and figure, each day at its own settings (a condition's "history")
"""
import base64
import csv
import html
import math
import statistics as st
from collections import OrderedDict
from pathlib import Path

from . import definition as D

# Two-sided 95 % t critical values, df 1..30 (beyond that 1.96 is close enough).
T95 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.160, 2.145, 2.131,
       2.120, 2.110, 2.101, 2.093, 2.086, 2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042]
SEAT_COLORS = ['#2a6fdb', '#d9822b', '#2e9e5b', '#8e44ad', '#c0392b', '#16a085', '#7f8c8d']
DAY_COLORS = ['#2a6fdb', '#d9822b', '#2e9e5b', '#8e44ad', '#c0392b']


# ---------- data ----------
def load_rows(path):
    with open(path, encoding='utf-8') as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        try:
            r['value'] = float(r['score'])
        except (TypeError, ValueError):
            r['value'] = None
    return rows


def stats(v):
    """(mean, sd, n); nan mean for no values."""
    v = [x for x in v if x is not None]
    if not v:
        return float('nan'), 0.0, 0
    return st.mean(v), (st.stdev(v) if len(v) > 1 else 0.0), len(v)


def ci95(v):
    """Half-width of the 95 % confidence interval of the mean (t distribution)."""
    m, s, n = stats(v)
    if n < 2:
        return float('nan')
    t = T95[n - 2] if n - 1 <= len(T95) else 1.96
    return t * s / math.sqrt(n)


def fmt(v):
    m, s, n = stats(v)
    return f'{m:5.2f} (sd {s:.2f}, n={n})' if n else '  –   (n=0)'


class Results:
    """The rows of one CSV, with lookups by part, item, condition, attribute and listener."""

    def __init__(self, plan, rows):
        self.plan, self.rows = plan, rows
        seats = [s['id'] for s in plan['sessions']['seats']] + ['S']
        key = lambda k: (int(''.join(c for c in k if c.isdigit()) or 0), seats.index(k[-1]) if k[-1] in seats else 99)
        self.listeners = sorted({r['listener'] for r in rows}, key=key)
        self.days = sorted({r['date'] for r in rows})
        self.seats = [x for x in seats if any(r['seat'] == x for r in rows)]

    def vals(self, **kw):
        return [r['value'] for r in self.rows if r['value'] is not None and all(r.get(k) == v for k, v in kw.items())]

    def count(self, **kw):
        return sum(1 for r in self.rows if all(r.get(k) == v for k, v in kw.items()))

    def first(self, listener):
        return next(r for r in self.rows if r['listener'] == listener)

    def sub(self, day):
        return Results(self.plan, [r for r in self.rows if r['date'] == day])


def blind_parts(plan, res):
    """Blind parts with questions that appear in the results (switched-off ones included if they were run)."""
    return [p for p in plan['parts'] if p['kind'] == 'blind' and p['questions'] and res.count(part=p['id'])]


def rate_parts(plan, res):
    return [p for p in plan['parts'] if p['kind'] == 'rate' and p['questions'] and res.count(part=p['id'])]


def design_condition(p):
    return next((c for c, v in p['conditions'].items() if v['design']), None)


def numeric_axis(plan, p):
    """The one numeric setting a blind part varies (e.g. the woofer level), or None."""
    keys = [k for k in p['conditions'][p['samples'][0]]['settings']
            if len({str(c['settings'][k]) for c in p['conditions'].values()}) > 1]
    if len(keys) == 1 and plan['settings'].get(keys[0], {}).get('unit'):
        return keys[0]
    return None


def paired_diff(res, p, cond, q):
    """Per listener: mean score at `cond` minus mean score at the design condition (listeners who heard both)."""
    d0 = design_condition(p)
    out = []
    for k in res.listeners:
        a, b = res.vals(part=p['id'], condition=cond, attribute=q, listener=k), res.vals(part=p['id'], condition=d0, attribute=q, listener=k)
        if a and b:
            out.append(st.mean(a) - st.mean(b))
    return out


# ---------- numbers ----------
def numbers(plan, res, source=''):
    t, out = plan['test'], []
    p = out.append
    p(f'{t["title"]}' + ''.join(f', {x}' for x in (t.get('group'), t.get('room')) if x))
    p(f'source: {source}, {len(res.rows)} rows, {len(res.listeners)} listeners, '
      f'{"day " + res.days[0] if len(res.days) == 1 else "days " + ", ".join(res.days)}')
    seat_label = {s['id']: s['label'].lower() for s in plan['sessions']['seats']}
    seat_label['S'] = 'solo'
    p('')
    p('Listeners')
    for k in res.listeners:
        r = res.first(k)
        extra = ', '.join(f'{q["id"].replace("_", " ")} {r.get(q["id"], "")}' for q in plan['listener_questions'] if q['id'] in r)
        p(f'  {k}: session {r["session"]}, seat {seat_label.get(r["seat"], r["seat"])}, {r["date"]}' + (f', {extra}' if extra else ''))
    for part in rate_parts(plan, res):
        pid, items = part['id'], [i['id'] for i in part['items']]
        p('')
        p(f'Part {pid}, the design; mean per track ({", ".join(plan["tracks"][i["track"]]["name"] for i in part["items"])}), then all tracks')
        for q in part['questions']:
            per = '  '.join(f'{stats(res.vals(part=pid, item=i, attribute=q))[0]:5.2f}' for i in items)
            p(f'  {q:14} {per}   all {fmt(res.vals(part=pid, attribute=q))}')
        if 'overall' in part['questions']:
            p('  by seat, overall:  ' + '  '.join(f'{seat_label.get(s, s)} {stats(res.vals(part=pid, seat=s, attribute="overall"))[0]:.2f}'
                                                    for s in res.seats))
    for part in blind_parts(plan, res):
        pid, d0, axis = part['id'], design_condition(part), numeric_axis(plan, part)
        p('')
        p(f'{part.get("title") or "Part " + pid}: ' + ', '.join(f'{c} = {_cond_text(plan, part, c, res.days)}' for c in part['conditions']))
        fin = {'best': 'best_sample', 'preference': 'preferred'}.get(part['final'])
        for c in part['conditions']:
            for name, ds in versions(plan, part, c, res.days):
                sub = Results(plan, [r for r in res.rows if r['date'] in ds])
                chosen = f', chosen {sub.count(part=pid, attribute=fin, condition=c)}' if fin else ''
                p(f'  {name:4} ' + ', '.join(f'{q} {fmt(sub.vals(part=pid, condition=c, attribute=q))}' for q in part['questions']) + chosen)
        if part['final'] in ('best', 'preference'):
            fin = {'best': 'best_sample', 'preference': 'preferred'}[part['final']]
            p(f'  no difference chosen: {res.count(part=pid, attribute=fin, condition="none")}')
        if d0:
            p(f'  paired difference to the design ({d0}), per listener, mean [95 % CI]:')
            for c in part['conditions']:
                if c == d0:
                    continue
                for name, ds in versions(plan, part, c, res.days):
                    sub = Results(plan, [r for r in res.rows if r['date'] in ds])
                    for q in part['questions']:
                        v = paired_diff(sub, part, c, q)
                        if v:
                            m, h = st.mean(v), ci95(v)
                            p(f'    {name} - {d0} {q:14} {m:+.2f} [{m - h:+.2f}, {m + h:+.2f}] (n={len(v)})' if not math.isnan(h)
                              else f'    {name} - {d0} {q:14} {m:+.2f} (n={len(v)})')
        rep = next((c for c in part['samples'] if part['samples'].count(c) > 1), None)
        if rep and 'overall' in part['questions']:
            p(f'  repeat of {rep}, overall (first, second):')
            for k in res.listeners:
                rs = sorted((r for r in res.rows if r['listener'] == k and r['part'] == pid and r['condition'] == rep
                             and r['attribute'] == 'overall'), key=lambda r: r['item'])
                if len(rs) >= 2:
                    a, b = rs[0]['value'], rs[1]['value']
                    p(f'    {k}: {a:.0f}, {b:.0f}  (difference {abs(b - a):.0f}{", inconsistent" if abs(b - a) > 3 else ""})')
    picks = [r for r in res.rows if r['part'] == 'tune']
    if picks:
        p('')
        p('Tuning by ear (solo, chosen by hand, not blind)')
        for r in picks:
            p(f'  {r["listener"]} {r["attribute"]} {r["score"]} {r["item"]} {r["condition"]}'.rstrip())
    p('')
    p('Comments (verbatim)')
    for r in res.rows:
        if r['attribute'] == 'comment' and r['score'].strip():
            p(f'  {r["listener"]} {r["part"]} {r["item"]} {r["condition"]}: ' + ' '.join(r['score'].split()))
    return out


def _cond_text(plan, part, c, days):
    """'bass −2 dB · Woofer level -7.8 dB': the condition as it was on the days in the data. A setting whose
    value the label already names (e.g. 'Rp 3.3 Ω') is not repeated."""
    cd = part['conditions'][c]
    if cd['design']:
        return cd['label']
    norm = lambda t: t.replace('-', '−')
    per_day = OrderedDict()
    for day in days:
        lab, now = D.label_on(plan, part['id'], c, day), D.settings_on(plan, part['id'], c, day)
        bits = [f'{plan["settings"].get(k, {}).get("label", k)} {_val(plan, k, now[k])}'
                for k in cd['changes'] if norm(_val(plan, k, now[k])) not in norm(lab)]
        per_day[day] = lab + (f' · {"; ".join(bits)}' if bits else '')
    groups = OrderedDict()
    for d, v in per_day.items():
        groups.setdefault(v, []).append(d)
    return next(iter(groups)) if len(groups) == 1 else '; '.join(f'{v} on {", ".join(ds)}' for v, ds in groups.items())


def versions(plan, part, c, days):
    """[(name, days)]: a condition whose settings changed between the days in the data is split, e.g.
    [('L (to 2026-11-26)', [18 Nov, 26 Nov]), ('L', [27 Nov])], so different levels are never pooled."""
    groups = OrderedDict()
    for d in days:
        groups.setdefault(repr(sorted(D.settings_on(plan, part['id'], c, d).items(), key=str)), []).append(d)
    if len(groups) == 1:
        return [(c, list(days))]
    return [(f'{c} ({ds[0]}' + (f' to {ds[-1]})' if len(ds) > 1 else ')'), ds) for ds in groups.values()]


def _val(plan, k, v):
    u = plan['settings'].get(k, {}).get('unit')
    return f'{v:g} {u}' if u and isinstance(v, (int, float)) else str(v)


def compare_days(plan, res):
    if len(res.days) < 2:
        return []
    out = ['', 'Comparison by day: ' + ' | '.join(res.days)]
    c = out.append
    for part in rate_parts(plan, res):
        c(f'  Part {part["id"]}, all tracks:')
        for q in part['questions']:
            c(f'    {q:14} ' + ' | '.join(fmt(res.sub(d).vals(part=part['id'], attribute=q)) for d in res.days))
    for part in blind_parts(plan, res):
        c(f'  Part {part["id"]}:')
        for cnd in part['conditions']:
            for q in part['questions']:
                c(f'    {cnd:4} {q:14} ' + ' | '.join(fmt(res.sub(d).vals(part=part['id'], condition=cnd, attribute=q)) for d in res.days))
    return out


# ---------- figures ----------
def figures(plan, res, out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.size': 10, 'axes.grid': True, 'grid.alpha': 0.3, 'axes.spines.top': False,
                         'axes.spines.right': False, 'savefig.dpi': 160, 'savefig.bbox': 'tight'})
    Q = plan['questions']
    seats = res.seats
    color = {s: SEAT_COLORS[i % len(SEAT_COLORS)] for i, s in enumerate(seats)}
    seat_label = {s['id']: s['label'].lower() for s in plan['sessions']['seats']}
    seat_label['S'] = 'solo'
    files = []

    def scale_axis(ax, q):
        v = Q[q]['scale']['values']
        ax.set_ylim(min(v) - (0.2 if Q[q]['scale']['kind'] == 'amount' else 0), max(v) + 0.3)
        if Q[q]['scale']['kind'] == 'amount':
            ax.axhline(0, color='green', lw=1)
            ax.set_yticks(v, ['too little' if x == min(v) else 'too much' if x == max(v) else 'just right' if x == 0 else '' for x in v])

    def save(fig, name):
        fig.savefig(Path(out) / name); plt.close(fig); files.append(name)

    for part in rate_parts(plan, res):
        pid, items = part['id'], part['items']
        if 'overall' in part['questions']:                    # overall per track, every listener as a dot
            fig, ax = plt.subplots(figsize=(1.6 * len(items) + 1.6, 3.2))
            for j, it in enumerate(items):
                m = stats(res.vals(part=pid, item=it['id'], attribute='overall'))[0]
                ax.bar(j, m, color='#c9d6ea', width=0.6, zorder=1)
                ax.text(j, 0.35, f'mean {m:.1f}', ha='center', va='bottom', fontsize=9)
                for n, k in enumerate(res.listeners):
                    v = res.vals(part=pid, item=it['id'], attribute='overall', listener=k)
                    if v:
                        ax.plot(j - 0.2 + 0.4 * n / max(1, len(res.listeners) - 1), v[0], 'o', color=color[res.first(k)['seat']], zorder=3, ms=5)
            for s in seats:
                ax.plot([], [], 'o', color=color[s], label=f'{seat_label.get(s, s)} seat')
            ax.set_xticks(range(len(items)), [f'{plan["tracks"][i["track"]]["name"]}\n{(plan["tracks"][i["track"]].get("about") or "").split("·")[0].strip()}' for i in items], fontsize=8)
            ax.set_ylim(0, 10.5); ax.set_ylabel('overall, 0–10'); ax.legend(loc='lower right', fontsize=7)
            ax.set_title(f'Part {pid}: overall sound quality per track (bar = mean)', fontsize=10)
            save(fig, f'fig_{pid}_overall.png')
        five = [q for q in part['questions'] if Q[q]['scale']['kind'] != 'amount' and q != 'overall']
        amount = [q for q in part['questions'] if Q[q]['scale']['kind'] == 'amount']
        if five or amount:                                     # the attribute profile
            fig, axs = plt.subplots(1, 2, figsize=(7.8, 3.2), gridspec_kw={'width_ratios': [max(1, len(five)), max(1, len(amount))]})
            mk = 'os^Dv<>p'
            for ax, qs in ((axs[0], five), (axs[1], amount)):
                for j, q in enumerate(qs):
                    for i, it in enumerate(items):
                        ax.plot(j - 0.22 + 0.44 * i / max(1, len(items) - 1), stats(res.vals(part=pid, item=it['id'], attribute=q))[0],
                                mk[i % len(mk)], color='0.35', label=plan['tracks'][it['track']]['name'] if j == 0 and ax is axs[0] else None)
                    ax.hlines(stats(res.vals(part=pid, attribute=q))[0], j - 0.32, j + 0.32, color='k', lw=2)
                ax.set_xticks(range(len(qs)), [q.replace('_', '\n') for q in qs])
                if qs:
                    scale_axis(ax, qs[0])
            axs[0].set_title(f'Part {pid}: 1–5 scales (bar = all tracks)', fontsize=10); axs[0].legend(fontsize=7, loc='lower left')
            axs[1].set_title('amount scales', fontsize=10)
            fig.tight_layout(); save(fig, f'fig_{pid}_profile.png')

    for part in blind_parts(plan, res):
        pid, axis, conds = part['id'], numeric_axis(plan, part), list(part['conditions'])
        if axis:                                               # numeric setting: the real value on the x axis, per day
            xs = lambda c, day: D.settings_on(plan, pid, c, day)[axis]
            conds = sorted(conds, key=lambda c: xs(c, res.days[-1]))
        else:
            xs = lambda c, day: conds.index(c)
        qs = part['questions']
        fig, axs = plt.subplots(1, len(qs), figsize=(3.0 * len(qs) + 0.8, 3.1), squeeze=False)
        for ax, q in zip(axs[0], qs):
            for k in res.listeners:
                day = res.first(k)['date']
                y = [stats(res.vals(part=pid, condition=c, attribute=q, listener=k))[0] for c in conds]
                ax.plot([xs(c, day) for c in conds], y, 'o-', color=color[res.first(k)['seat']], alpha=0.55, lw=1)
            for di, day in enumerate(res.days):
                sub = res.sub(day)
                y = [stats(sub.vals(part=pid, condition=c, attribute=q))[0] for c in conds]
                ax.plot([xs(c, day) for c in conds], y, '-', color='k' if len(res.days) == 1 else DAY_COLORS[di % len(DAY_COLORS)],
                        lw=2.5, label='mean' if len(res.days) == 1 else f'mean {day}')
            if axis:
                ticks = sorted({xs(c, d) for c in conds for d in res.days})
                names = {xs(c, d): c for c in conds for d in res.days}
                ax.set_xticks(ticks, [f'{t:g}\n({names[t]})' for t in ticks], fontsize=8)
                ax.set_xlabel(f'{plan["settings"][axis]["label"]} [{plan["settings"][axis]["unit"]}]', fontsize=9)
            else:
                ax.set_xticks(range(len(conds)), [f'{c}\n{part["conditions"][c]["label"]}' for c in conds], fontsize=8)
                ax.set_xlim(-0.4, len(conds) - 0.6)
            scale_axis(ax, q)
            ax.set_title(f'{q.replace("_", " ")}', fontsize=10)
        for s in seats:
            axs[0][0].plot([], [], 'o-', color=color[s], alpha=0.55, label=f'{seat_label.get(s, s)} seat')
        hs, ls = axs[0][0].get_legend_handles_labels()
        fig.suptitle(f'{part.get("title") or "Part " + pid}: one line per listener', fontsize=10)
        fig.tight_layout()
        fig.legend(hs, ls, loc='upper center', bbox_to_anchor=(0.5, 0.0), ncol=min(4, len(ls)), fontsize=8, frameon=False)
        save(fig, f'fig_{pid}.png')
    return files


# ---------- report ----------
def report_html(plan, lines, files, out):
    t = plan['test']
    imgs = ''.join(f'<figure><img alt="{html.escape(f)}" src="data:image/png;base64,{base64.b64encode((Path(out) / f).read_bytes()).decode()}"></figure>'
                   for f in files)
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(t["title"])} · results</title><style>
body{{margin:0;background:#fff;color:#1b1c1e;font:15px/1.45 system-ui,sans-serif}}main{{max-width:900px;margin:0 auto;padding:20px}}
h1{{font-size:24px;margin:0 0 4px}}.sub{{color:#666a70;margin:0 0 16px}}figure{{margin:16px 0}}img{{max-width:100%}}
pre{{background:#f6f6f4;border:1px solid #dcdde0;border-radius:8px;padding:12px;overflow-x:auto;font-size:12.5px;line-height:1.4}}
</style></head><body><main>
<h1>{html.escape(t["title"])} · results</h1>
<p class="sub">{html.escape(" · ".join(x for x in (t.get("group"), t.get("course"), t.get("loudspeaker")) if x))}</p>
{imgs}
<h2>Numbers</h2><pre>{html.escape(chr(10).join(lines))}</pre>
<p class="sub">Made with the listening-test kit (python3 -m kit analyze). Mean (sd, n); a paired difference is each listener's
score at that condition minus their score at the design, with a 95 % confidence interval from the t distribution.</p>
</main></body></html>'''


def analyze(plan, csv_path, out, day=None):
    rows = load_rows(csv_path)
    if day:
        rows = [r for r in rows if r['date'] == day]
    if not rows:
        raise SystemExit(f'{csv_path}: no rows' + (f' on {day}' if day else ''))
    res = Results(plan, rows)
    Path(out).mkdir(parents=True, exist_ok=True)
    lines = numbers(plan, res, Path(csv_path).name) + compare_days(plan, res)
    (Path(out) / 'numbers.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    files = figures(plan, res, out)
    (Path(out) / 'report.html').write_text(report_html(plan, lines, files, out), encoding='utf-8')
    return lines, files
