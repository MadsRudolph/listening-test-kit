"""Runs the control panel's tests (control-panel/tests), the Worker and form tests (tests/worker/, Node 20+), the browser tests (tests/browser/, need `npm install`
and Chromium) and checks that web/src/plan.js is up to date."""
import shutil
import subprocess
import unittest
from pathlib import Path

import kit
from kit.definition import to_js

ROOT = Path(__file__).resolve().parent.parent


class TestServer(unittest.TestCase):
    def test_plan_js_is_built_from_the_example(self):
        want = to_js(kit.build(kit.load(ROOT / 'examples/system-d/test.json')))
        self.assertEqual((ROOT / 'web/src/plan.js').read_text(encoding='utf-8'), want,
                         'web/src/plan.js is stale: run  python3 -m kit build examples/system-d/test.json -o web/src/plan.js')

    @unittest.skipUnless(shutil.which('node'), 'node not installed')
    def test_worker(self):
        r = subprocess.run(['node', '--test', 'tests/worker/'], cwd=ROOT, capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout[-4000:] + r.stderr[-2000:])

    def test_control_panel(self):
        import sys
        r = subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', 'tests'], cwd=ROOT / 'control-panel',
                           capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-3000:])

    @unittest.skipUnless(shutil.which('node') and (ROOT / 'node_modules/playwright-core').exists(),
                         'browser tests need `npm install` (playwright-core) and Chromium')
    def test_browser(self):
        r = subprocess.run(['node', '--test', 'tests/browser/'], cwd=ROOT, capture_output=True, text=True, timeout=600)
        self.assertEqual(r.returncode, 0, r.stdout[-4000:] + r.stderr[-2000:])


if __name__ == '__main__':
    unittest.main()
