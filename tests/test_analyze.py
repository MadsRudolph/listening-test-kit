"""python3 -m kit analyze: numbers, figures and the report.

With made-up results (always) and, when LISTENING_RESULTS_DIR points at the private results, against the numbers
the original System D analysis printed for 18 and 26 Nov 2026 (results_*/numbers.txt).
"""
import csv
import importlib.util
import os
import random
import re
import tempfile
import unittest
from pathlib import Path

import kit
from kit import analyze as A

ROOT = Path(__file__).resolve().parent.parent
PLAN = kit.build(kit.load(ROOT / 'examples/system-d/test.json'), ROOT / 'examples/system-d')
HAVE_MPL = importlib.util.find_spec('matplotlib') is not None
COLS = ['listener', 'session', 'seat', 'date', 'group_member', 'experience', 'hearing', 'part', 'item', 'condition',
        'attribute', 'score', 'id', 'submitted']


def fake_csv(path, sessions=(1, 2, 3), day='2026-11-30', seed=1):
    """Made-up answers in the server's CSV format: D scores best, L is 'too little bass', H 'too much'."""
    rnd, rows = random.Random(seed), []
    for n in sessions:
        for seat in 'LMR':
            base = dict(listener=f'{n}{seat}', session=n, seat=seat, date=day, group_member='no', experience='music', hearing='no',
                        id=f'x{n}{seat}', submitted=f'{day}T10:00:00.000Z')
            for t in ('track1', 'track2', 'track3', 'track4'):
                for q in PLAN['parts'][0]['questions']:
                    lo, hi = min(PLAN['questions'][q]['scale']['values']), max(PLAN['questions'][q]['scale']['values'])
                    rows.append(dict(base, part='A', item=t, condition='D_R8', attribute=q, score=rnd.randint(lo, hi)))
            order = kit.order_for(PLAN, 'B', n)
            for i, c in enumerate(order):
                rows.append(dict(base, part='B', item=f'sample{i + 1}', condition=c, attribute='bass_amount', score={'L': -1, 'D': 0, 'H': 1}[c]))
                rows.append(dict(base, part='B', item=f'sample{i + 1}', condition=c, attribute='overall', score={'L': 6, 'D': 8, 'H': 7}[c] + (seat == 'M')))
            rows.append(dict(base, part='B', item='best', condition='D', attribute='best_sample', score=order.index('D') + 1))
            rows.append(dict(base, part='end', item='last', condition='', attribute='comment', score='more bass, "please", thanks'))
    with open(path, 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, COLS)
        w.writeheader()
        w.writerows(rows)


class TestNumbers(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.csv = Path(self.tmp.name) / 'r.csv'
        fake_csv(self.csv)

    def tearDown(self):
        self.tmp.cleanup()

    def test_condition_means_and_paired_differences(self):
        res = A.Results(PLAN, A.load_rows(self.csv))
        text = '\n'.join(A.numbers(PLAN, res, 'r.csv'))
        self.assertIn('9 listeners', text)
        self.assertRegex(text, r'\n  L    bass_amount -1\.00 \(sd 0\.00, n=9\), overall  6\.33 \(sd 0\.50, n=9\), chosen 0')
        self.assertRegex(text, r'\n  D    bass_amount  0\.00 \(sd 0\.00, n=18\), overall  8\.33 \(sd 0\.49, n=18\), chosen 9')
        self.assertIn('L - D overall        -2.00 [-2.00, -2.00] (n=9)', text)
        self.assertIn('repeat of D, overall (first, second):', text)
        self.assertIn('more bass, "please", thanks', text)
        self.assertNotIn('Part C', text)                      # not in the data: not reported

    def test_paired_ci(self):
        self.assertAlmostEqual(A.ci95([1, 2, 3]), 4.303 * 1 / 3 ** 0.5, places=3)
        self.assertTrue(A.ci95([1]) != A.ci95([1]))           # nan for one value

    def test_versions_keep_different_levels_apart(self):
        b = kit.definition.part(PLAN, 'B')
        self.assertEqual(A.versions(PLAN, b, 'D', ['2026-11-18', '2026-11-27']), [('D', ['2026-11-18', '2026-11-27'])])
        self.assertEqual(A.versions(PLAN, b, 'L', ['2026-11-18', '2026-11-26', '2026-11-27']),
                         [('L (2026-11-18 to 2026-11-26)', ['2026-11-18', '2026-11-26']), ('L (2026-11-27)', ['2026-11-27'])])
        self.assertEqual(A._cond_text(PLAN, b, 'L', ['2026-11-26']), 'bass −2 dB · Woofer level -7.8 dB')
        self.assertEqual(A._cond_text(PLAN, kit.definition.part(PLAN, 'C'), 'R3', ['2026-11-26']), 'Rp 3.3 Ω')

    @unittest.skipUnless(HAVE_MPL, 'matplotlib not installed')
    def test_figures_and_report(self):
        out = Path(self.tmp.name) / 'out'
        lines, files = A.analyze(PLAN, self.csv, out)
        self.assertEqual(files, ['fig_A_overall.png', 'fig_A_profile.png', 'fig_B.png'])
        for f in files + ['numbers.txt', 'report.html']:
            self.assertGreater((out / f).stat().st_size, 1000, f)
        html = (out / 'report.html').read_text(encoding='utf-8')
        self.assertIn('data:image/png;base64,', html)
        self.assertIn('System D listening test · results', html)

    @unittest.skipUnless(HAVE_MPL, 'matplotlib not installed')
    def test_two_days_are_compared(self):
        other = Path(self.tmp.name) / 'r2.csv'
        fake_csv(other, sessions=(4,), day='2026-11-27', seed=2)
        both = Path(self.tmp.name) / 'both.csv'
        both.write_text(self.csv.read_text(encoding='utf-8') + ''.join(other.read_text(encoding='utf-8').splitlines(True)[1:]))
        lines, _ = A.analyze(PLAN, both, Path(self.tmp.name) / 'o2')
        text = '\n'.join(lines)
        self.assertIn('Comparison by day: 2026-11-27 | 2026-11-30', text)
        lines, _ = A.analyze(PLAN, both, Path(self.tmp.name) / 'o3', day='2026-11-27')
        self.assertIn('3 listeners', '\n'.join(lines))


def results_dirs():
    d = os.environ.get('LISTENING_RESULTS_DIR')
    return sorted(p for p in Path(d).glob('results_2026-11-*') if (p / 'numbers.txt').exists()) if d else []


@unittest.skipUnless(results_dirs(), 'set LISTENING_RESULTS_DIR to compare with the original analysis (private)')
class TestAgainstTheOriginalAnalysis(unittest.TestCase):
    """Every mean (sd, n) the original analysis printed must come out the same."""

    def test_same_numbers(self):
        for d in results_dirs():
            old = (d / 'numbers.txt').read_text(encoding='utf-8')
            csv_file = next(d.glob('listening_results_*.csv'))
            res = A.Results(PLAN, A.load_rows(csv_file))
            new = '\n'.join(A.numbers(PLAN, res, csv_file.name))
            checked = 0
            for q in PLAN['parts'][0]['questions']:                       # Part A, all tracks
                m = re.search(rf'\n  {q} +[-\d. ]+ all +(-?[\d.]+ \(sd [\d.]+, n=\d+\))', old)
                self.assertIn(f'all {m.group(1)}', new.replace('all  ', 'all '), f'{d.name} A {q}')
                checked += 1
            for c, q, old_q in [(c, q, oq) for c in 'LDH' for q, oq in (('overall', 'overall'), ('bass_amount', 'bass amount'))] + \
                               [(c, q, oq) for c in ('R8', 'R3') for q, oq in (('overall', 'overall'), ('treble_amount', 'treble amount'), ('treble_smooth', 'smoothness'))]:
                m = re.search(rf'\n  {c}[ :(][^\n]*?{old_q} +(-?[\d.]+ \(sd [\d.]+, n=\d+\))', old)
                line = re.search(rf'\n  {c} +([^\n]*)', new).group(1)
                self.assertRegex(line, rf'{q} +{re.escape(m.group(1))}', f'{d.name} {c} {q}')
                checked += 1
            for c in 'LDH':
                want = re.search(rf'\n  {c} \([^\n]*chosen best (\d+)', old).group(1)
                self.assertRegex(re.search(rf'\n  {c} +([^\n]*)', new).group(1), rf'chosen {want}$', f'{d.name} {c} chosen')
            self.assertEqual(checked, 7 + 6 + 6)


if __name__ == '__main__':
    unittest.main()
