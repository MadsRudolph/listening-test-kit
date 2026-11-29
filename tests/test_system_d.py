"""Regression: examples/system-d/test.json must describe exactly the test that the current code runs.

The frozen System D server (tests/legacy/worker_v0.js), the phone form and the control panel have the test
written into them. These
tests read those files as text and compare: the orders, conditions, gains, questions and answer keys must
all match the plan built from the definition. Once phases 2-4 make the code read the plan, these become the
proof that nothing changed for listeners.

Optional: set LISTENING_RESULTS_DIR to a folder with the real results CSVs (results_*/listening_results_*.csv,
kept private) to check that the plan decodes every recorded answer to the same hidden condition the server did.
"""
import ast
import csv
import json
import os
import re
import unittest
from pathlib import Path

import kit
from kit import questions as Q

ROOT = Path(__file__).resolve().parent.parent
# The server's own copy of the test is gone since phase 2; the frozen System D server is the yardstick.
WORKER = (ROOT / 'tests/legacy/worker_v0.js').read_text(encoding='utf-8')
FORM = (ROOT / 'tests/legacy/index_v0.html').read_text(encoding='utf-8')            # the frozen System D form
PANEL_HTML = (ROOT / 'tests/legacy/panel_v0.html').read_text(encoding='utf-8')               # the frozen System D panel
PANEL_PY = (ROOT / 'tests/legacy/control_panel_v0.py').read_text(encoding='utf-8')
PLAN = kit.build(kit.load(ROOT / 'examples/system-d/test.json'), ROOT / 'examples/system-d')


def js_object(src, name):
    """Parse a small JS object literal `const NAME = { … };` (numbers, strings, arrays) into Python."""
    m = re.search(r'const ' + name + r' = (\{.*?\});', src, re.S)
    assert m, f'{name} not found'
    body = re.sub(r'//[^\n]*', '', m.group(1))
    body = re.sub(r'([{,]\s*)([A-Za-z_]\w*)(\s*:)', r"\1'\2'\3", body)        # bare keys -> strings
    body = re.sub(r'([{,]\s*)(\d+)(\s*:)', r'\1\2\3', body)
    return ast.literal_eval(body)


class TestOrders(unittest.TestCase):
    def test_part_b_matches_the_server_table(self):
        order_b = js_object(WORKER, 'ORDER_B')
        self.assertEqual(len(kit.definition.part(PLAN, 'B')['orders']), len(order_b))
        for session in range(1, 25):
            self.assertEqual(kit.order_for(PLAN, 'B', session), order_b[(session - 1) % 6 + 1], session)

    def test_part_b_matches_the_panel_table(self):
        b = js_object(PANEL_HTML, 'B_ORDER')
        for session in range(1, 25):
            self.assertEqual(''.join(kit.order_for(PLAN, 'B', session)), b[(session - 1) % 6 + 1])

    def test_part_c_matches_server_and_panel(self):
        order_c = js_object(WORKER, 'ORDER_C')
        self.assertIn("row(n) % 2 === 1 ? ['R8', 'R3'] : ['R3', 'R8']", PANEL_HTML)
        for session in range(1, 25):
            want = order_c[(session - 1) % 6 + 1]
            self.assertEqual(kit.order_for(PLAN, 'C', session), want)
            self.assertEqual(want, ['R8', 'R3'] if kit.order_row(PLAN, 'C', session) % 2 == 1 else ['R3', 'R8'])

    def test_part_d_matches_the_panel(self):
        self.assertIn("row(n) % 2 === 1 ? ['open', 'plugged'] : ['plugged', 'open']", PANEL_HTML)
        for session in range(1, 13):
            odd = kit.order_row(PLAN, 'D', session) % 2 == 1
            self.assertEqual(kit.order_for(PLAN, 'D', session), ['open', 'plugged'] if odd else ['plugged', 'open'])

    def test_solo_draws_from_the_same_samples(self):
        self.assertIn("shuffled(['D', 'D', 'L', 'H'])", WORKER)
        self.assertEqual(sorted(kit.definition.part(PLAN, 'B')['samples']), sorted(['D', 'D', 'L', 'H']))


class TestSettings(unittest.TestCase):
    def test_design(self):
        self.assertEqual(js_object(PANEL_HTML, 'DESIGN_GAINS'), {'output1': -5.8, 'output2': 0})
        self.assertEqual({k: PLAN['design'][k] for k in ('woofer', 'midtw')}, {'woofer': -5.8, 'midtw': 0})
        self.assertIn("const DESIGN = [['Out 1', '−5.8 dB'], ['Rp', '8.2 Ω'], ['Vent', '160 mm']];", PANEL_HTML)
        self.assertEqual(PLAN['design']['Rp'], '8.2 Ω')

    def test_minidsp_outputs(self):
        # the panel sends the woofer to output index 0 and mid/tweeter to 1 (gain_command(exe, index, gain))
        self.assertIn('for index, gain in ((0, g1), (1, g2))', PANEL_PY)
        self.assertEqual(PLAN['automation']['minidsp_2x4hd']['outputs'], {'woofer': 0, 'midtw': 1})
        self.assertEqual(PLAN['automated'], {'woofer': 'minidsp_2x4hd', 'midtw': 'minidsp_2x4hd'})

    def test_the_new_panel_allows_exactly_the_old_levels(self):
        import sys
        sys.path.insert(0, str(ROOT / 'control-panel'))
        import control_panel as cp
        self.assertEqual(cp.MiniDSPControl.OUTPUT1_GAINS, (-11.6, -5.8, 0.0))
        self.assertEqual(cp.MiniDSPControl.OUTPUT2_GAINS, (0.0,))
        self.assertEqual(cp.MiniDSPControl.MANUAL_RANGE, ((-18.0, 0.0), (-6.0, 0.0)))
        self.assertEqual(cp.MiniDSPControl.DESIGN, (-5.8, 0.0))
        self.assertEqual(cp.MiniDSPControl.FILTER_FILES, {0: 'MiniDSP_woofer_out1.txt', 1: 'MiniDSP_midtw_out2.txt'})
        self.assertEqual(cp.MiniDSPControl.FILTER_BIQUADS, 2)

    def test_part_b_levels(self):
        conds = kit.definition.part(PLAN, 'B')['conditions']
        self.assertEqual({k: v['settings']['woofer'] for k, v in conds.items()}, js_object(PANEL_HTML, 'GAIN_DB'))
        m = re.search(r'OUTPUT1_GAINS = \(([^)]*)\)', PANEL_PY)
        self.assertEqual(sorted(float(x) for x in m.group(1).split(',') if x.strip()),
                         sorted(v['settings']['woofer'] for v in conds.values()))
        self.assertTrue(all(v['settings']['midtw'] == 0 and v['automatic'] for v in conds.values()))
        self.assertTrue(conds['D']['design'])
        self.assertTrue(kit.definition.part(PLAN, 'B')['solo'])

    def test_levels_before_27_nov(self):
        # tests 1 and 2 (18 and 26 Nov 2026) used L -7.8 and H -3.8 dB (comment in worker.js)
        self.assertIn('tests 1 and 2, 18 and 26 Nov 2026: L -7.8, D -5.8, H -3.8 dB', WORKER)
        for day, want in (('2026-11-18', {'L': -7.8, 'D': -5.8, 'H': -3.8}), ('2026-11-26', {'L': -7.8, 'D': -5.8, 'H': -3.8}),
                          ('2026-11-27', {'L': -11.6, 'D': -5.8, 'H': 0})):
            self.assertEqual({c: kit.settings_on(PLAN, 'B', c, day)['woofer'] for c in 'LDH'}, want, day)

    def test_tune_page_ranges_match_the_server(self):
        m = re.search(r"GAIN_RANGE = \{ out1: \[(-?\d+), (-?\d+)\], out2: \[(-?\d+), (-?\d+)\] \}", WORKER)
        self.assertEqual([PLAN['settings']['woofer']['range'], PLAN['settings']['midtw']['range']],
                         [[int(m.group(1)), int(m.group(2))], [int(m.group(3)), int(m.group(4))]])

    def test_part_c_is_by_hand(self):
        c = kit.definition.part(PLAN, 'C')
        self.assertEqual(c['conditions']['R3']['changes'], {'Rp': '3.3 Ω'})
        self.assertEqual(c['conditions']['R3']['by_hand'], ['Rp'])
        self.assertTrue(c['conditions']['R8']['design'])
        self.assertFalse(c['solo'])
        self.assertEqual(js_object(PANEL_HTML, 'RP'), {'R8': '8.2 Ω', 'R3': '3.3 Ω'})


class TestQuestions(unittest.TestCase):
    def test_ranges_match_the_server(self):
        for pid, name in (('A', 'A_ATTR'), ('B', 'B_ATTR'), ('C', 'C_ATTR')):
            server = js_object(WORKER, name)
            p = kit.definition.part(PLAN, pid)
            self.assertEqual(list(server), p['questions'], pid)          # same questions, same order
            for q, (lo, hi) in server.items():
                v = PLAN['questions'][q]['scale']['values']
                self.assertEqual((min(v), max(v)), (lo, hi), q)

    def test_wording_matches_the_form(self):
        for pid, name in (('A', 'PART_A_ITEMS'), ('B', 'PART_B_ITEMS'), ('C', 'PART_C_ITEMS')):
            m = re.search(r'const ' + name + r' = \[(.*?)\];', FORM, re.S)
            items = re.findall(r"\['(\w+)', '([^']*)'", m.group(1))
            self.assertEqual([i[0] for i in items], kit.definition.part(PLAN, pid)['questions'])
            for qid, title in items:
                self.assertEqual(PLAN['questions'][qid]['title'], title)
        for label in Q.AMOUNT['labels']:
            self.assertIn(f"'{label}'", FORM)
        for lo, hi in (('1 boomy, muddy', '5 tight, clean'), ('1 harsh, sharp "s" sounds', '5 smooth')):
            self.assertIn(f"Q15('{lo}', '{hi}')", FORM)
        self.assertIn(Q.OVERALL['lo'], FORM)
        for q in Q.LISTENER.values():
            self.assertIn(q['title'], FORM)
        self.assertIn(Q.CLOSING['last_change']['title'], FORM)

    def test_tracks_match_the_form(self):
        m = re.search(r'const TRACKS = (\[\[.*?\]\]);', FORM, re.S)
        form = ast.literal_eval(m.group(1))
        self.assertEqual([[t['id'], t['name'], t['about']] for t in PLAN['tracks']], form)

    def test_seats_match_the_server(self):
        self.assertIn("['L', 'M', 'R', 'S'].includes(a.seat)", WORKER)
        self.assertEqual([s['id'] for s in PLAN['sessions']['seats']], ['L', 'M', 'R'])


class TestAnswerKeys(unittest.TestCase):
    """The keys the plan names must be the keys the form sends and the server validates."""

    def test_keys(self):
        a, b, c = (kit.definition.part(PLAN, x) for x in 'ABC')
        self.assertEqual(a['answer_keys'][0]['key'], 'A_track1_bass_amount')
        self.assertEqual(len(a['answer_keys']), 4 * 7)
        self.assertEqual(b['sample_ids'], ['sample1', 'sample2', 'sample3', 'sample4'])
        self.assertEqual(b['comment_keys'][0], 'B_comment_sample1')
        self.assertEqual((b['final_key'], c['final_key'], c['run_key'], a['note_key']), ('B_best', 'C_pref', 'C_run', 'A_note'))
        self.assertEqual(c['final_values'], ['X', 'Y', 'no difference'])
        self.assertEqual(b['final_values'], ['1', '2', '3', '4', 'no difference'])
        for k in ('`${part}_${item}_${attr}`', "'B_best'", "'C_pref'", "'C_run'", "'A_note'", "'B_comment_sample' + k", "'last_change'"):
            self.assertIn(k, FORM)
        self.assertIn('a[`B_${s}_${k}`]', WORKER)
        self.assertIn('a[`C_${s}_${k}`]', WORKER)


def results_files():
    d = os.environ.get('LISTENING_RESULTS_DIR')
    return sorted(Path(d).glob('results_*/listening_results_*.csv')) if d else []


@unittest.skipUnless(results_files(), 'set LISTENING_RESULTS_DIR to check against the real (private) results')
class TestRealResults(unittest.TestCase):
    def test_every_recorded_condition_decodes_the_same(self):
        n = 0
        for f in results_files():
            with f.open(encoding='utf-8') as fh:
                rows = list(csv.DictReader(fh))
            by_listener = {}
            for r in rows:
                if r['seat'] == 'S' or r['part'] not in ('B', 'C'):
                    continue
                session = int(r['session'])
                if r['item'] in ('best', 'preference'):
                    p = kit.definition.part(PLAN, r['part'])
                    v = r['score']
                    want = 'none' if v == 'no difference' else kit.condition_for(
                        PLAN, r['part'], session, int(v) if r['part'] == 'B' else p['sample_ids'].index(v) + 1)
                else:
                    want = kit.condition_for(PLAN, r['part'], session, r['item'])
                self.assertEqual(r['condition'], want, f'{f.name}: {r["listener"]} {r["part"]} {r["item"]}')
                by_listener.setdefault(r['listener'], 0)
                n += 1
            self.assertGreater(len(by_listener), 0, f.name)
        self.assertGreater(n, 50)


if __name__ == '__main__':
    unittest.main()
