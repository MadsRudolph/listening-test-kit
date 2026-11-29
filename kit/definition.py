"""Test definitions: load one file, check it, and expand it into the plan that the server, the phone form,
the control panel and the analysis all read.

    plan = build(load('examples/system-d/test.json'))      # raises DefinitionError with every problem found

The plan is plain JSON: no logic is needed to use it, only lookups. The one rule shared by every part of the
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
RE_DATE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
MINIDSP_OUTPUTS = 4                    # the 2x4 HD has outputs 0..3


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

    def gains(self, g, where, outputs):
        for k, v in self.obj(g, where).items():
            if k not in outputs:
                self.err(f'{where}: "{k}" is not one of the outputs ({", ".join(outputs) or "none defined"})')
            elif not _num(v):
                self.err(f'{where}: the gain for "{k}" must be a number in dB')
            else:
                lo, hi = outputs[k].get('range', [-18, 0])
                if not lo <= v <= hi:
                    self.err(f'{where}: {k} {v:g} dB is outside its range {lo:g}..{hi:g} dB')
                if abs(v * 10 - round(v * 10)) > 1e-6:
                    self.err(f'{where}: {k} {v:g} dB has more than one decimal (the MiniDSP takes 0.1 dB steps)')

    def by_hand(self, b, where, known):
        for k, v in self.obj(b, where).items():
            if k not in known:
                self.err(f'{where}: "{k}" is not one of the by-hand settings ({", ".join(known) or "none defined"})')
            elif not isinstance(v, str) or not v.strip():
                self.err(f'{where}: the value for "{k}" must be a text the operator can read, e.g. "3.3 Ω"')


def check(d):
    """Return the list of problems (empty = fine)."""
    c = _Checker(d)
    if not isinstance(d, dict):
        return ['the definition must be one JSON object { … }']
    if d.get('kit') != KIT_VERSION:
        c.err(f'"kit" must be {KIT_VERSION} (the format version this kit reads)')
    t = c.obj(d.get('test'), '"test"')
    if not isinstance(t.get('title'), str) or not t.get('title', '').strip():
        c.err('"test" needs a "title"')

    outputs = c.obj(d.get('outputs', {}), '"outputs"')
    used = Counter()
    for name, o in outputs.items():
        o = c.obj(o, f'output "{name}"')
        if not RE_ID.match(name):
            c.err(f'output name "{name}": use lower-case letters, digits and _ (e.g. "woofer")')
        idx = o.get('minidsp_output')
        if not (isinstance(idx, int) and not isinstance(idx, bool) and 0 <= idx < MINIDSP_OUTPUTS):
            c.err(f'output "{name}": "minidsp_output" must be 0..{MINIDSP_OUTPUTS - 1} (Out 1 is 0)')
        else:
            used[idx] += 1
        rg = o.get('range', [-18, 0])
        if not (isinstance(rg, list) and len(rg) == 2 and all(_num(x) for x in rg) and rg[0] < rg[1]):
            c.err(f'output "{name}": "range" must be [lowest, highest] in dB, e.g. [-18, 0]')
            o['range'] = [-18, 0]
        elif rg[1] > 0:
            c.err(f'output "{name}": the range goes above 0 dB; the kit never raises a gain above 0 dB')
    for idx, n in used.items():
        if n > 1:
            c.err(f'two outputs use MiniDSP output {idx}')
    known_bh = c.obj(d.get('by_hand', {}), '"by_hand"')

    design = c.obj(d.get('design'), '"design"')
    dg = c.obj(design.get('gains', {}), '"design" "gains"')
    c.gains(dg, 'design gains', outputs)
    for name in outputs:
        if name not in dg:
            c.err(f'"design" "gains" has no value for output "{name}"')
    db = c.obj(design.get('by_hand', {}), '"design" "by_hand"')
    c.by_hand(db, 'design by_hand', known_bh)
    for name in known_bh:
        if name not in db:
            c.err(f'"design" "by_hand" has no value for "{name}" (the operator must know the starting setting)')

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
        usb_only = True
        for cn, cd in conds.items():
            cd = c.obj(cd, f'{where} condition "{cn}"')
            if not RE_COND.match(cn):
                c.err(f'{where}: condition name "{cn}": letters and digits only, at most 12')
            c.gains(cd.get('gains', {}), f'{where} condition {cn}', outputs)
            c.by_hand(cd.get('by_hand', {}), f'{where} condition {cn}', known_bh)
            if cd.get('by_hand'):
                usb_only = False
            for h in c.lst(cd.get('history', []), f'{where} condition {cn} "history"'):
                h = c.obj(h, f'{where} condition {cn} history entry')
                if not (isinstance(h.get('until'), str) and RE_DATE.match(h['until'])):
                    c.err(f'{where} condition {cn}: each history entry needs "until": "YYYY-MM-DD"')
                c.gains(h.get('gains', {}), f'{where} condition {cn} history', outputs)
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
        if p.get('solo') is True and not usb_only:
            c.err(f'{where}: "solo": true needs every condition set over USB; a by-hand change needs someone outside')
        if p.get('solo') not in (None, True, False, 'optional'):
            c.err(f'{where}: "solo" must be true, false or "optional"')
    if len(set(pids)) != len(pids):
        c.err('two parts have the same id')
    if not parts:
        c.err('"parts" needs at least one part')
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


def build(d):
    """Check, then expand into the plan. Raises DefinitionError."""
    problems = check(d)
    if problems:
        raise DefinitionError(problems)
    d = copy.deepcopy(d)
    tracks = d['tracks']
    tix = {t['id']: i for i, t in enumerate(tracks)}
    rating = {**Q.RATING, **d.get('questions', {})}
    design = {'gains': dict(d['design']['gains']), 'by_hand': dict(d['design'].get('by_hand', {}))}
    plan = {
        'kit': KIT_VERSION, 'test': d['test'], 'outputs': d.get('outputs', {}), 'by_hand': d.get('by_hand', {}),
        'design': design, 'sessions': d['sessions'], 'tracks': tracks,
        'listener_questions': [dict(id=q, **Q.LISTENER[q]) for q in d.get('listener_questions', [])],
        'closing_questions': [dict(id=q, key=q, **Q.CLOSING[q]) for q in d.get('closing_questions', [])],
        'questions': {}, 'parts': [],
    }
    for p in d['parts']:
        out = {k: p[k] for k in ('id', 'kind', 'title', 'intro') if k in p}
        out.update(enabled=p.get('enabled', True), optional=bool(p.get('optional', False)),
                   solo=p.get('solo', True if p['kind'] == 'blind' else 'optional'), questions=list(p.get('questions', [])))
        for q in out['questions']:
            plan['questions'][q] = rating[q]
        pid, keys = p['id'], []
        if p['kind'] == 'rate':
            out['items'] = [dict(id=t, track=tix[t], key=f'{pid}_{t}') for t in p['tracks']]
            keys += [dict(key=f'{pid}_{t}_{q}', question=q) for t in p['tracks'] for q in out['questions']]
            if p.get('note'):
                out['note_key'] = f'{pid}_note'
        else:
            conds = {}
            for cn, cd in p['conditions'].items():
                gains = {**design['gains'], **cd.get('gains', {})}
                bh = {**design['by_hand'], **cd.get('by_hand', {})}
                hist = [dict(until=h['until'], gains={**gains, **h.get('gains', {})}) for h in cd.get('history', [])]
                conds[cn] = dict(label=cd.get('label', cn), gains=gains, by_hand=bh, usb=not cd.get('by_hand'),
                                 design=gains == design['gains'] and bh == design['by_hand'], history=hist)
            samples = list(p['samples'])
            rows = [_split(r, p['conditions']) for r in p['orders']] if 'orders' in p else _orders.balanced(samples)
            sids = list(p.get('sample_ids') or [f'sample{k}' for k in range(1, len(samples) + 1)])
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
    return plan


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


def gains_on(plan, pid, condition, date):
    """The gains a condition had on a given day ("YYYY-MM-DD"), taking its history into account."""
    c = part(plan, pid)['conditions'][condition]
    for h in sorted(c['history'], key=lambda h: h['until']):
        if date <= h['until']:
            return h['gains']
    return c['gains']
