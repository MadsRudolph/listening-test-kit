"""The checker explains mistakes in plain words, and generated orders are balanced."""
import contextlib
import copy
import io
import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path

import kit
from kit import orders
from kit.definition import part

ROOT = Path(__file__).resolve().parent.parent
GOOD = kit.load(ROOT / 'examples/system-d/test.json')


def problems(change):
    d = copy.deepcopy(GOOD)
    change(d)
    return kit.check(d)


def P(d, pid):
    return next(p for p in d['parts'] if p['id'] == pid)


class TestCheck(unittest.TestCase):
    def test_the_example_is_fine(self):
        self.assertEqual(kit.check(GOOD), [])

    def assertProblem(self, change, *words):
        ps = problems(change)
        self.assertTrue(any(all(w in p for w in words) for p in ps), f'{words} not in {ps}')

    def test_unknown_track(self):
        self.assertProblem(lambda d: P(d, 'B')['play'].append('track9'), 'part B', 'track9', 'not in "tracks"')

    def test_gain_out_of_range(self):
        self.assertProblem(lambda d: P(d, 'B')['conditions']['H'].update(gains={'woofer': 3}), 'outside its range')

    def test_gain_above_zero_range(self):
        self.assertProblem(lambda d: d['outputs']['woofer'].update(range=[-18, 6]), 'above 0 dB')

    def test_gain_too_fine(self):
        self.assertProblem(lambda d: P(d, 'B')['conditions']['H'].update(gains={'woofer': -1.25}), 'one decimal')

    def test_unknown_output(self):
        self.assertProblem(lambda d: P(d, 'B')['conditions']['H'].update(gains={'tweeter': -1}), '"tweeter" is not one of the outputs')

    def test_order_row_not_a_reordering(self):
        def ch(d):
            P(d, 'B')['orders'][2] = 'DLLH'
        self.assertProblem(ch, 'order row 3', 'DLLH', 'not a reordering')

    def test_sample_not_a_condition(self):
        self.assertProblem(lambda d: P(d, 'B')['samples'].append('X'), 'sample "X" is not one of its conditions')

    def test_solo_needs_usb(self):
        self.assertProblem(lambda d: P(d, 'C').update(solo=True), 'part C', 'by-hand change needs someone outside')

    def test_by_hand_unknown(self):
        self.assertProblem(lambda d: P(d, 'C')['conditions']['R3'].update(by_hand={'Rq': '1 Ω'}), '"Rq" is not one of the by-hand')

    def test_design_must_cover_every_output(self):
        self.assertProblem(lambda d: d['design']['gains'].pop('midtw'), 'no value for output "midtw"')

    def test_seat_s_is_reserved(self):
        self.assertProblem(lambda d: d['sessions']['seats'].append({'id': 'S', 'label': 'x'}), 'not "S"')

    def test_duplicate_part(self):
        self.assertProblem(lambda d: d['parts'].append(copy.deepcopy(P(d, 'B'))), 'two parts have the same id')

    def test_unknown_question(self):
        self.assertProblem(lambda d: P(d, 'A')['questions'].append('loudness'), 'question "loudness" is not in the library')

    def test_track_without_source(self):
        def ch(d):
            del d['tracks'][0]['spotify']
        self.assertProblem(ch, 'track track1', '"file"')

    def test_all_problems_at_once(self):
        def ch(d):
            P(d, 'B')['play'].append('nope')
            d['design']['gains']['woofer'] = 5
            d['kit'] = 2
        self.assertGreaterEqual(len(problems(ch)), 3)

    def test_build_raises_with_every_problem(self):
        d = copy.deepcopy(GOOD)
        d['kit'] = 2
        with self.assertRaises(kit.DefinitionError) as e:
            kit.build(d)
        self.assertIn('"kit" must be 1', str(e.exception))

    def test_bad_json_names_the_line(self):
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / 'x.json'
            f.write_text('// a comment\n{\n  "kit": 1,\n  "test": {"title": "x"}\n  "parts": []\n}\n')
            with self.assertRaises(kit.DefinitionError) as e:
                kit.load(f)
            self.assertIn('line 5', str(e.exception))

    def test_comments_and_urls_survive(self):
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / 'x.json'
            f.write_text('// top\n{"a": "https://example.org/x"}\n')
            self.assertEqual(kit.load(f), {'a': 'https://example.org/x'})


class TestOrders(unittest.TestCase):
    def test_williams_is_balanced(self):
        for n in range(2, 8):
            rows = orders.williams(n)
            self.assertEqual(len(rows), n if n % 2 == 0 else 2 * n)
            for r in rows:
                self.assertEqual(sorted(r), list(range(n)))
            for pos in range(n):                                  # every condition equally often in every position
                self.assertEqual(len(set(Counter(r[pos] for r in rows).values())), 1, (n, pos))
            follows = Counter((r[i], r[i + 1]) for r in rows for i in range(n - 1))
            self.assertEqual(len(set(follows.values())), 1, n)    # every ordered pair equally often
            self.assertEqual(len(follows), n * (n - 1), n)

    def test_repeated_conditions(self):
        rows = orders.balanced(['D', 'D', 'L', 'H'])
        self.assertEqual(len(rows), 4)
        for pos in range(4):
            self.assertEqual(Counter(r[pos] for r in rows), Counter({'D': 2, 'L': 1, 'H': 1}))
        self.assertNotEqual(rows[0][0], rows[0][1])               # the two D are spread out

    def test_a_part_without_orders_gets_balanced_ones(self):
        d = copy.deepcopy(GOOD)
        del P(d, 'C')['orders']
        plan = kit.build(d)
        c = part(plan, 'C')
        self.assertTrue(c['orders_generated'])
        self.assertEqual(c['orders'], [['R8', 'R3'], ['R3', 'R8']])
        self.assertEqual(kit.order_for(plan, 'C', 3), ['R8', 'R3'])

    def test_plan_is_json(self):
        plan = kit.build(GOOD)
        self.assertEqual(json.loads(json.dumps(plan)), plan)


class TestCli(unittest.TestCase):
    def test_check_and_build(self):
        from kit.__main__ import main
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / 'plan.json'
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(['build', str(ROOT / 'examples/system-d/test.json'), '-o', str(out)]), 0)
            self.assertEqual(json.loads(out.read_text())['test']['group'], 'Group 10')
            bad = Path(t) / 'bad.json'
            bad.write_text(json.dumps({'kit': 1}))
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual(main(['check', str(bad)]), 1)
            self.assertIn('problem(s) to fix', err.getvalue())


if __name__ == '__main__':
    unittest.main()
