"""Test definitions: load one file, check it, and expand it into the plan that the server, the phone form,
the control panel and the analysis all read.

    plan = build(load('examples/system-d/test.json'))      # raises DefinitionError with every problem found

A test is a set of *settings* (anything a condition changes: a gain, a resistor, a vent) that the operator sets
by hand. *Automation* is optional: a device such as a MiniDSP 2x4 HD can take over some settings, which is what
makes solo rounds possible. The plan is plain JSON: no logic is needed to use it, only lookups. The one rule shared by every part of the
kit is the order row of a group session, ((session - 1) mod rows) + 1; see condition_for().
"""
import copy
import json
import re
from collections import Counter
from pathlib import Path

from . import orders as _orders
from . import questions as Q

KIT_VERSION = 1
PART_KINDS = ('rate', 'blind')
FINALS = ('best', 'preference', 'none')
RE_PART = re.compile(r'^[A-Z]$')
RE_ID = re.compile(r'^[a-z][a-z0-9_]{0,30}$')
RE_COND = re.compile(r'^[A-Za-z0-9]{1,12}$')
RE_SET = re.compile(r'^[A-Za-z][A-Za-z0-9_]{0,30}$')
RE_DATE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
MINIDSP_OUTPUTS = 2                    # the 2x4 HD has outputs 0..3; the panel drives Out 1 and Out 2 (0, 1)
AUTOMATION = ('minidsp_2x4hd',)        # devices the kit can drive (optional)


class DefinitionError(ValueError):
    """Everything wrong with a definition, one plain sentence per problem."""

    def __init__(self, problems):
        self.problems = list(problems)
        super().__init__('\n'.join(f'- {p}' for p in self.problems))


def load(path):
    """Read a definition. Whole-line // comments are allowed (JSON otherwise)."""
    text = Path(path).read_text(encoding='utf-8')
    body = '\n'.join('' if line.lstrip().startswith('//') else line for line in text.splitlines())
    try:
        return json.loads(body)
    except json.JSONDecodeError as e:
        raise DefinitionError([f'{Path(path).name} is not valid JSON: {e.msg} at line {e.lineno}, column {e.colno}']) from None


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) != float('inf')


class _Checker:
    def __init__(self, d):
        self.d, self.p = d, []

    def err(self, msg):
        self.p.append(msg)

    def obj(self, v, where):
        if not isinstance(v, dict):
            self.err(f'{where} must be an object {{ … }}')
            return {}
        return v

    def lst(self, v, where):
        if not isinstance(v, list):
            self.err(f'{where} must be a list [ … ]')
            return []
        return v

    def values(self, v, where, settings):
        """A {setting: value} map: known settings, numbers for settings with a unit (within range), text otherwise."""
        for k, val in self.obj(v, where).items():
            st = settings.get(k)
            if st is None:
                self.err(f'{where}: "{k}" is not one of the settings ({", ".join(settings) or "none defined"})')
            elif st.get('unit') or 'range' in st:        # numeric (a range without a unit is reported once, at the setting)
                if not _num(val):
                    self.err(f'{where}: {k} must be a number' + (f' in {st["unit"]}' if st.get('unit') else ''))
                elif 'range' in st and isinstance(st['range'], list) and len(st['range']) == 2:
                    lo, hi = st['range']
                    if not lo <= val <= hi:
                        self.err(f'{where}: {k} {val:g} {st.get("unit", "")} is outside its range {lo:g}..{hi:g}'.replace('  ', ' '))
            elif not isinstance(val, str) or not val.strip():
                self.err(f'{where}: {k} must be a text the operator can read, e.g. "3.3 Ω"')


def check(d, base=None):
    """Return the list of problems (empty = fine). `base`: the test file's folder, to check referenced files."""
    c = _Checker(d)
    if not isinstance(d, dict):
        return ['the definition must be one JSON object { … }']
    if d.get('kit') != KIT_VERSION:
        c.err(f'"kit" must be {KIT_VERSION} (the format version this kit reads)')
    t = c.obj(d.get('test'), '"test"')
    if not isinstance(t.get('title'), str) or not t.get('title', '').strip():
        c.err('"test" needs a "title"')

    settings = c.obj(d.get('settings', {}), '"settings"')
    for name, st in settings.items():
        st = c.obj(st, f'setting "{name}"')
        if not RE_SET.match(name):
            c.err(f'setting name "{name}": letters, digits and _ (e.g. "woofer", "Rp")')
        if not st.get('label'):
            c.err(f'setting "{name}": needs a "label" (what the operator reads, e.g. "Woofer level")')
        rg = st.get('range')
        if rg is not None:
            if not st.get('unit'):
                c.err(f'setting "{name}": a "range" needs a "unit" (e.g. "dB")')
            if not (isinstance(rg, list) and len(rg) == 2 and all(_num(x) for x in rg) and rg[0] < rg[1]):
                c.err(f'setting "{name}": "range" must be [lowest, highest], e.g. [-18, 0]')
                st.pop('range', None)
    design = c.obj(d.get('design'), '"design"')
    c.values(design, 'design', settings)
    for name in settings:
        if name not in design:
            c.err(f'"design" has no value for "{name}" (every condition starts from the design)')

    auto = c.obj(d.get('automation', {}), '"automation"')
    automated = {}
    for dev, conf in auto.items():
        if dev not in AUTOMATION:
            c.err(f'automation "{dev}" is not supported (supported: {", ".join(AUTOMATION)}); leave it out to set everything by hand')
            continue
        conf = c.obj(conf, f'automation "{dev}"')
        for k in conf:
            if k not in ('outputs', 'filters', 'filter_biquads'):
                c.err(f'automation {dev}: unknown key "{k}" (use "outputs" and, optionally, "filters" and "filter_biquads")')
        fb = conf.get('filter_biquads')
        if fb is not None and not (isinstance(fb, int) and not isinstance(fb, bool) and 1 <= fb <= 4):
            c.err(f'automation {dev}: "filter_biquads" must be 1..4 (biquads per output in each filter file)')
        used = Counter()
        for name, idx in c.obj(conf.get('outputs', {}), f'automation {dev} "outputs"').items():
            st = settings.get(name)
            if st is None:
                c.err(f'automation {dev}: "{name}" is not one of the settings')
                continue
            if st.get('unit') != 'dB':
                c.err(f'automation {dev}: "{name}" must be a gain setting ("unit": "dB") to be set by the MiniDSP')
            if not (isinstance(idx, int) and not isinstance(idx, bool) and 0 <= idx < MINIDSP_OUTPUTS):
                c.err(f'automation {dev}: "{name}" needs MiniDSP output 0 or 1 (Out 1 is 0; the panel drives Out 1 and Out 2)')
            else:
                used[idx] += 1
            rg = st.get('range')
            if not (isinstance(rg, list) and len(rg) == 2):
                c.err(f'automation {dev}: "{name}" needs a "range" so the kit knows the safe limits')
            elif rg[1] > 0:
                c.err(f'automation {dev}: the range of "{name}" goes above 0 dB; the kit never raises a gain above 0 dB')
            if name in automated:
                c.err(f'"{name}" is automated twice')
            automated[name] = dev
        for idx, n in used.items():
            if n > 1:
                c.err(f'automation {dev}: two settings use MiniDSP output {idx}')
        for out, f in c.obj(conf.get('filters', {}), f'automation {dev} "filters"').items():
            if out not in ('0', '1'):
                c.err(f'automation {dev} filters: "{out}" must be "0" (Out 1) or "1" (Out 2)')
            if not isinstance(f, str) or not f.strip():
                c.err(f'automation {dev} filters: Out {out} needs a file name (relative to the test file)')
            elif base is not None and not (Path(base) / f).is_file():
                c.err(f'automation {dev} filters: {f} not found next to the test file')

    def check_auto_values(vals, where):
        for k, v in (vals or {}).items():
            if automated.get(k) == 'minidsp_2x4hd' and _num(v) and abs(v * 10 - round(v * 10)) > 1e-6:
                c.err(f'{where}: {k} {v:g} dB has more than one decimal (the MiniDSP takes 0.1 dB steps)')
    check_auto_values(design, 'design')

    s = c.obj(d.get('sessions'), '"sessions"')
    seats = c.lst(s.get('seats'), '"sessions" "seats"')
    ids = [x.get('id') if isinstance(x, dict) else None for x in seats]
    for sid in ids:
        if not (isinstance(sid, str) and RE_PART.match(sid)) or sid == 'S':
            c.err(f'seat id {sid!r}: one capital letter, and not "S" (S is the solo listener)')
    if len(set(ids)) != len(ids):
        c.err('two seats have the same id')
    if not seats:
        c.err('"sessions" "seats" needs at least one seat')

    tracks = c.lst(d.get('tracks'), '"tracks"')
    tids = []
    for i, tr in enumerate(tracks):
        tr = c.obj(tr, f'track {i + 1}')
        tid = tr.get('id')
        if not (isinstance(tid, str) and RE_ID.match(tid)):
            c.err(f'track {i + 1}: "id" must be lower-case letters, digits and _ (e.g. "track1")')
        tids.append(tid)
        if not tr.get('name'):
            c.err(f'track {tid or i + 1}: needs a "name" (what listeners see, e.g. "Track 1")')
        if not (tr.get('spotify') or tr.get('file')):
            c.err(f'track {tid or i + 1}: give a "file" (recommended) or a "spotify" link')
        if not (_num(tr.get('length', 0)) and tr.get('length', 0) > 0):
            c.err(f'track {tid or i + 1}: "length" must be the excerpt length in seconds')
        if not (_num(tr.get('start', 0)) and tr.get('start', 0) >= 0):
            c.err(f'track {tid or i + 1}: "start" must be seconds from the beginning (0 or more)')
    if len(set(tids)) != len(tids):
        c.err('two tracks have the same id')
    tids = set(t for t in tids if t)

    custom = c.obj(d.get('questions', {}), '"questions"')
    rating = {**Q.RATING, **custom}
    for name, spec in custom.items():
        sc = c.obj(spec, f'question "{name}"').get('scale')
        if not (isinstance(sc, dict) and isinstance(sc.get('values'), list) and isinstance(sc.get('labels'), list)
                and len(sc['values']) == len(sc['labels']) > 1 and all(isinstance(v, int) for v in sc['values'])):
            c.err(f'question "{name}": "scale" needs "values" (whole numbers) and as many "labels"')
    for q in c.lst(d.get('listener_questions', []), '"listener_questions"'):
        if q not in Q.LISTENER:
            c.err(f'listener question "{q}" is not in the library ({", ".join(Q.LISTENER)})')
    for q in c.lst(d.get('closing_questions', []), '"closing_questions"'):
        if q not in Q.CLOSING:
            c.err(f'closing question "{q}" is not in the library ({", ".join(Q.CLOSING)})')

    parts = c.lst(d.get('parts'), '"parts"')
    pids = []
    for i, p in enumerate(parts):
        p = c.obj(p, f'part {i + 1}')
        pid = p.get('id')
        where = f'part {pid}' if isinstance(pid, str) else f'part {i + 1}'
        if not (isinstance(pid, str) and RE_PART.match(pid)):
            c.err(f'{where}: "id" must be one capital letter (A, B, …)')
        pids.append(pid)
        kind = p.get('kind')
        if kind not in PART_KINDS:
            c.err(f'{where}: "kind" must be "rate" (each track rated as it is) or "blind" (hidden conditions)')
            continue
        for q in c.lst(p.get('questions', []), f'{where} "questions"'):
            if q not in rating:
                c.err(f'{where}: question "{q}" is not in the library or in "questions"')
        if p.get('enabled', True) and kind == 'rate' and not p.get('questions'):
            c.err(f'{where}: a rate part needs at least one question')
        if kind == 'rate':
            for tid in c.lst(p.get('tracks'), f'{where} "tracks"'):
                if tid not in tids:
                    c.err(f'{where}: track "{tid}" is not in "tracks"')
            if p.get('solo') not in (None, True, False, 'optional'):
                c.err(f'{where}: "solo" must be true, false or "optional"')
            continue
        for tid in c.lst(p.get('play'), f'{where} "play"'):
            if tid not in tids:
                c.err(f'{where}: track "{tid}" in "play" is not in "tracks"')
        if not p.get('play'):
            c.err(f'{where}: "play" needs at least one track (what every sample plays)')
        conds = c.obj(p.get('conditions'), f'{where} "conditions"')
        all_auto = True
        for cn, cd in conds.items():
            cd = c.obj(cd, f'{where} condition "{cn}"')
            if not RE_COND.match(cn):
                c.err(f'{where}: condition name "{cn}": letters and digits only, at most 12')
            sets = cd.get('set', {})
            c.values(sets, f'{where} condition {cn}', settings)
            check_auto_values(sets, f'{where} condition {cn}')
            if any(k not in automated for k in c.obj(sets, f'{where} condition {cn} "set"')):
                all_auto = False
            for h in c.lst(cd.get('history', []), f'{where} condition {cn} "history"'):
                h = c.obj(h, f'{where} condition {cn} history entry')
                if not (isinstance(h.get('until'), str) and RE_DATE.match(h['until'])):
                    c.err(f'{where} condition {cn}: each history entry needs "until": "YYYY-MM-DD"')
                c.values(h.get('set', {}), f'{where} condition {cn} history', settings)
                if 'label' in h and not isinstance(h['label'], str):
                    c.err(f'{where} condition {cn}: a history "label" must be a text')
        samples = c.lst(p.get('samples'), f'{where} "samples"')
        for sm in samples:
            if sm not in conds:
                c.err(f'{where}: sample "{sm}" is not one of its conditions ({", ".join(conds)})')
        if len(samples) < 2:
            c.err(f'{where}: a blind part needs at least two samples')
        sids = p.get('sample_ids')
        if sids is not None:
            sids = c.lst(sids, f'{where} "sample_ids"')
            if len(sids) != len(samples):
                c.err(f'{where}: "sample_ids" must name each of the {len(samples)} samples')
            if len(set(sids)) != len(sids) or not all(isinstance(x, str) and RE_COND.match(x) for x in sids):
                c.err(f'{where}: "sample_ids" must be different short names (letters and digits)')
        if 'orders' in p:
            rows = c.lst(p['orders'], f'{where} "orders"')
            if not rows:
                c.err(f'{where}: "orders" is empty; leave it out to have balanced orders made for you')
            for k, row in enumerate(rows, start=1):
                r = _split(row, conds)
                if r is None or Counter(r) != Counter(samples):
                    c.err(f'{where}: order row {k} ({_show(row)}) is not a reordering of the samples ({_show(samples)})')
        if p.get('final', 'none') not in FINALS:
            c.err(f'{where}: "final" must be "best", "preference" or "none"')
        if p.get('solo') is True and not all_auto:
            c.err(f'{where}: "solo": true needs every change done by automation (e.g. the MiniDSP); '
                  'a change by hand needs someone outside the room')
        if p.get('solo') not in (None, True, False, 'optional'):
            c.err(f'{where}: "solo" must be true, false or "optional"')
    if len(set(pids)) != len(pids):
        c.err('two parts have the same id')
    # A solo listener must be able to finish the form: a rated blind part that cannot run solo must be optional.
    rated_blind = [p for p in parts if isinstance(p, dict) and p.get('enabled', True) and p.get('kind') == 'blind' and p.get('questions')]

    def runs_solo(p):
        if p.get('solo') is not None:
            return p.get('solo') is True
        return all(k in automated for cd in (p.get('conditions') or {}).values() if isinstance(cd, dict) for k in (cd.get('set') or {}))
    if s.get('solo') and any(runs_solo(p) for p in rated_blind):
        for p in rated_blind:
            if not runs_solo(p) and not p.get('optional'):
                c.err(f'part {p.get("id")}: solo rounds skip it (it needs a change by hand), so it must be "optional": true; '
                      'or set "solo": false under "sessions"')
    if not parts:
        c.err('"parts" needs at least one part')
    for p in parts:
        if not isinstance(p, dict):
            continue
        if 'operator_note' in p and not isinstance(p['operator_note'], str):
            c.err(f'part {p.get("id")}: "operator_note" must be a text')
        if 'auto' in p and not isinstance(p['auto'], bool):
            c.err(f'part {p.get("id")}: "auto" must be true or false')
    for i, it in enumerate(c.lst(d.get('setup', []), '"setup"')):
        it = c.obj(it, f'setup item {i + 1}')
        if not (isinstance(it.get('id'), str) and isinstance(it.get('what'), str)):
            c.err(f'setup item {i + 1}: needs an "id" and a "what" (one line), "how" is optional')
        if it.get('tool') not in (None, 'tones', 'level'):
            c.err(f'setup item {i + 1}: "tool" can be "tones" (check-tone buttons) or "level" (play the level track)')
    cues = d.get('cues')
    if cues is not None:
        if not isinstance(cues, str) or not cues.strip():
            c.err('"cues" must be the folder (next to the test file) with the spoken cues, e.g. "cues"')
        elif base is not None and not (Path(base) / cues).is_dir():
            c.err(f'"cues": the folder {cues} is not next to the test file')
    if d.get('output_device') is not None and not isinstance(d.get('output_device'), str):
        c.err('"output_device" must be the name of the audio interface, e.g. "Schiit Modi"')
    dnc = d.get('do_not_change', [])
    if not (isinstance(dnc, list) and all(isinstance(x, str) for x in dnc)):
        c.err('"do_not_change" must be a list of short texts')
    srv = d.get('server')
    if srv is not None and not (isinstance(srv, str) and re.match(r'^https?://[^\s/]+', srv)):
        c.err('"server" must be the web address of the phone form, e.g. "https://listening.example.org"')
    return c.p


def _split(row, conds):
    """An order row as a list. "DLDH" is allowed when every condition name is one character."""
    if isinstance(row, list):
        return row
    if isinstance(row, str) and all(len(n) == 1 for n in conds):
        return list(row)
    return None


def _show(row):
    return row if isinstance(row, str) else ' '.join(map(str, row))


def build(d, base=None):
    """Check, then expand into the plan. Raises DefinitionError. `base`: the test file's folder."""
    problems = check(d, base)
    if problems:
        raise DefinitionError(problems)
    d = copy.deepcopy(d)
    tracks = d['tracks']
    tix = {t['id']: i for i, t in enumerate(tracks)}
    rating = {**Q.RATING, **d.get('questions', {})}
    design = dict(d['design'])
    automation = d.get('automation', {})
    automated = {k: dev for dev, m in automation.items() for k in m.get('outputs', {})}
    plan = {
        'kit': KIT_VERSION, 'test': d['test'], 'settings': d.get('settings', {}), 'design': design,
        'automation': automation, 'automated': automated, 'sessions': d['sessions'], 'tracks': tracks,
        'listener_questions': [dict(id=q, **Q.LISTENER[q]) for q in d.get('listener_questions', [])],
        'closing_questions': [dict(id=q, key=q, **Q.CLOSING[q]) for q in d.get('closing_questions', [])],
        'questions': {}, 'parts': [], 'setup': d.get('setup', []), 'server': d.get('server', ''),
        'do_not_change': d.get('do_not_change', []), 'output_device': d.get('output_device', ''),
        'cues': d.get('cues', ''),
    }
    for p in d['parts']:
        out = {k: p[k] for k in ('id', 'kind', 'title', 'intro') if k in p}
        out.update(operator_note=p.get('operator_note', ''), auto=p.get('auto', True))
        out.update(enabled=p.get('enabled', True), optional=bool(p.get('optional', False)),
                   solo=p.get('solo', 'optional' if p['kind'] == 'rate' else None), questions=list(p.get('questions', [])))
        for q in out['questions']:
            plan['questions'][q] = rating[q]
        pid, keys = p['id'], []
        if p['kind'] == 'rate':
            out['items'] = [dict(id=t, track=tix[t], key=f'{pid}_{t}') for t in p['tracks']]
            keys += [dict(key=f'{pid}_{t}_{q}', question=q) for t in p['tracks'] for q in out['questions']]
            if p.get('note'):
                out['note_key'] = f'{pid}_note'
            if out['solo'] == 'optional':
                out['run_key'] = f'{pid}_run'            # a solo listener may skip this part
        else:
            conds = {}
            for cn, cd in p['conditions'].items():
                changes = dict(cd.get('set', {}))
                full = {**design, **changes}
                hist = [dict(until=h['until'], settings={**full, **h.get('set', {})}, label=h.get('label', cd.get('label', cn)))
                        for h in cd.get('history', [])]
                conds[cn] = dict(label=cd.get('label', cn), settings=full, changes=changes,
                                 by_hand=sorted(k for k in changes if k not in automated),
                                 automatic=all(k in automated for k in changes), design=full == design, history=hist)
            samples = list(p['samples'])
            rows = [_split(r, p['conditions']) for r in p['orders']] if 'orders' in p else _orders.balanced(samples)
            sids = list(p.get('sample_ids') or [f'sample{k}' for k in range(1, len(samples) + 1)])
            if out['solo'] is None:                    # default: solo when nothing needs a hand outside
                out['solo'] = all(c['automatic'] for c in conds.values())
            out.update(play=[tix[t] for t in p['play']], conditions=conds, samples=samples, orders=rows,
                       orders_generated='orders' not in p, sample_ids=sids, final=p.get('final', 'none'),
                       comment=bool(p.get('comment', False)))
            keys += [dict(key=f'{pid}_{s}_{q}', question=q) for s in sids for q in out['questions']]
            if out['comment']:
                out['comment_keys'] = [f'{pid}_comment_{s}' for s in sids]
            if out['final'] == 'best':
                out['final_key'], out['final_values'] = f'{pid}_best', [str(k) for k in range(1, len(sids) + 1)] + ['no difference']
            elif out['final'] == 'preference':
                out['final_key'], out['final_values'] = f'{pid}_pref', sids + ['no difference']
            if out['optional']:
                out['run_key'] = f'{pid}_run'
        out['answer_keys'] = keys
        plan['parts'].append(out)
    # Rate parts play the design. In the results it is named after the design condition of each blind part
    # that is rated (System D: "D_R8" = Out 1 at D and Rp 8.2 ohm), or "design" when there is none.
    names = [next((c for c, v in p['conditions'].items() if v['design']), None)
             for p in plan['parts'] if p['kind'] == 'blind' and p['enabled'] and p['questions']]
    plan['design_label'] = '_'.join(n for n in names if n) or 'design'
    return plan


def to_js(plan):
    """The plan as an ES module, for the Worker and the browser pages (no JSON import needed)."""
    return ('// Generated by `python3 -m kit build`: do not edit, change the test definition instead.\n'
            'export default ' + json.dumps(plan, indent=1, ensure_ascii=False) + ';\n')


# ---------- lookups (the same rules the server and the panel use) ----------
def part(plan, pid):
    return next(p for p in plan['parts'] if p['id'] == pid)


def order_row(plan, pid, session):
    """1-based order row of a group session."""
    return (int(session) - 1) % len(part(plan, pid)['orders']) + 1


def order_for(plan, pid, session):
    """The conditions of a blind part in sample order, for a group session."""
    p = part(plan, pid)
    return list(p['orders'][order_row(plan, pid, session) - 1])


def condition_for(plan, pid, session, sample):
    """The hidden condition of one sample ("sample2", "X", or a 1-based number) in a group session."""
    p = part(plan, pid)
    k = sample - 1 if isinstance(sample, int) else p['sample_ids'].index(sample)
    return order_for(plan, pid, session)[k]


def label_on(plan, pid, condition, date):
    """A condition's label on a given day (a history entry may carry the label it had then)."""
    c = part(plan, pid)['conditions'][condition]
    for h in sorted(c['history'], key=lambda h: h['until']):
        if date <= h['until']:
            return h.get('label', c['label'])
    return c['label']


def settings_on(plan, pid, condition, date):
    """The settings a condition had on a given day ("YYYY-MM-DD"), taking its history into account."""
    c = part(plan, pid)['conditions'][condition]
    for h in sorted(c['history'], key=lambda h: h['until']):
        if date <= h['until']:
            return h['settings']
    return c['settings']
