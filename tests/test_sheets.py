"""kit sheets: the printable questionnaire never gives the conditions away; the operator sheet has every order."""
import re
import tempfile
import unittest
from pathlib import Path

import kit
from kit import sheets

ROOT = Path(__file__).resolve().parent.parent
TESTS = [(ROOT / 'test.json', ROOT), (ROOT / 'examples/crossover-demo/test.json', ROOT / 'examples/crossover-demo')]


def plans():
    for f, base in TESTS:
        yield f.parent.name, kit.build(kit.load(f), base)


class TestQuestionnaire(unittest.TestCase):
    def test_no_condition_or_setting_reaches_the_listener(self):
        for name, plan in plans():
            text = re.sub(r'<[^>]+>', ' ', sheets.questionnaire(plan))
            self.assertNotIn(plan['test']['title'], text, f'{name}: the test title can say what is varied')
            for p in plan['parts']:
                if p['kind'] != 'blind':
                    continue
                for c, v in p['conditions'].items():
                    if len(c) > 1:                                   # one-letter ids (L, D, H) also occur in words
                        self.assertNotRegex(text, rf'\b{re.escape(c)}\b', f'{name}: condition {c}')
                    self.assertNotIn(v['label'], text, f'{name}: label of {c}')
                    for k, val in v['changes'].items():
                        self.assertNotIn(plan['settings'][k]['label'], text, f'{name}: setting {k}')

    def test_every_question_and_sample_is_there(self):
        for name, plan in plans():
            html = sheets.questionnaire(plan)
            for p in plan['parts']:
                if not p['enabled'] or not p['questions']:
                    continue
                for q in p['questions']:
                    self.assertIn(plan['questions'][q]['title'], html, f'{name} {q}')
                if p['kind'] == 'blind':
                    for sid in p['sample_ids']:
                        self.assertIn(f'Sample {sid[6:] if sid.startswith("sample") else sid}', html, name)
            self.assertNotIn('Part D', html)                         # switched off: not on the paper


class TestOperatorSheet(unittest.TestCase):
    def test_every_order_row(self):
        for name, plan in plans():
            html = sheets.operator_sheet(plan)
            blind = [p for p in plan['parts'] if p['kind'] == 'blind']
            rows = max(len(p['orders']) for p in blind)
            for r in range(1, rows + 1):
                cells = [c for p in blind for c in p['orders'][(r - 1) % len(p['orders'])]]
                self.assertIn('<tr><td>' + str(r) + '</td>' + ''.join(f'<td>{c}</td>' for c in cells) + '</tr>', html, f'{name} row {r}')
            self.assertIn('For the operator only', html)

    def test_table_rows_match_every_session_when_parts_have_different_row_counts(self):
        import copy, re as _re
        d = kit.load(ROOT / 'examples/crossover-demo/test.json')
        b = next(p for p in d['parts'] if p['id'] == 'B')
        b['conditions']['BW4'] = {'label': 'BW4', 'set': {'crossover': 'BW4 (preset 3)'}}
        b['samples'] = ['LR4', 'LR4', 'BW2', 'BW4']            # repeats: 4 rotation rows; Part C: 6 Williams rows
        plan = kit.build(d, ROOT / 'examples/crossover-demo')
        self.assertEqual([len(p['orders']) for p in plan['parts'] if p['kind'] == 'blind'], [4, 6])
        html = sheets.operator_sheet(plan)
        self.assertIn('mod 12', html)
        rows = {int(m.group(1)): _re.findall(r'<td>([^<]*)</td>', m.group(2))
                for m in _re.finditer(r'<tr><td>(\d+)</td>((?:<td>[^<]*</td>)+)</tr>', html.split('The hidden orders')[1].split('Session log')[0])}
        self.assertEqual(len(rows), 12)
        for n in range(1, 37):
            want = kit.order_for(plan, 'B', n) + kit.order_for(plan, 'C', n)
            self.assertEqual(rows[(n - 1) % 12 + 1], want, f'session {n}')
        self.assertNotIn('Solo rounds', html)                    # this test has no solo rounds

    def test_positive_gains_keep_their_sign(self):
        _, plan = list(plans())[1]
        self.assertIn('Tweeter level +2 dB', sheets.operator_sheet(plan))

    def test_files_are_written(self):
        _, plan = next(plans())
        with tempfile.TemporaryDirectory() as t:
            files = sheets.write_sheets(plan, t)
            self.assertEqual([f.name for f in files], ['questionnaire.html', 'operator-sheet.html'])
            self.assertTrue(all(f.stat().st_size > 2000 for f in files))


if __name__ == '__main__':
    unittest.main()
