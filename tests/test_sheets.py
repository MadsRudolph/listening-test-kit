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

    def test_files_are_written(self):
        _, plan = next(plans())
        with tempfile.TemporaryDirectory() as t:
            files = sheets.write_sheets(plan, t)
            self.assertEqual([f.name for f in files], ['questionnaire.html', 'operator-sheet.html'])
            self.assertTrue(all(f.stat().st_size > 2000 for f in files))


if __name__ == '__main__':
    unittest.main()
