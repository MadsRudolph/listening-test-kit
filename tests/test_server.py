"""Runs the control panel's tests (control-panel/tests), the Worker and form tests (tests/worker/, Node 20+), the browser tests (tests/browser/, need `npm install`
and Chromium) and checks that web/src/plan.js is up to date."""
import os
import shutil
import sys
import subprocess
import unittest
from pathlib import Path

import kit
from kit.definition import to_js

ROOT = Path(__file__).resolve().parent.parent


class TestServer(unittest.TestCase):
    def test_plan_js_is_built_from_test_json(self):
        want = to_js(kit.build(kit.load(ROOT / 'test.json'), ROOT))
        self.assertEqual((ROOT / 'web/src/plan.js').read_text(encoding='utf-8'), want,
                         'web/src/plan.js is stale: run  python3 -m kit build test.json -o web/src/plan.js')

    def test_root_test_json_is_the_system_d_example(self):
        # test.json starts as a copy of the example; only the filter paths differ (relative to its own folder)
        a = kit.build(kit.load(ROOT / 'test.json'), ROOT)
        b = kit.build(kit.load(ROOT / 'examples/system-d/test.json'), ROOT / 'examples/system-d')
        fa, fb = (x['automation']['minidsp_2x4hd'].pop('filters') for x in (a, b))
        ca, cb = a.pop('cues'), b.pop('cues')                                   # also relative to its own folder
        self.assertEqual(a, b)
        self.assertEqual(ca, 'examples/system-d/' + cb)
        self.assertEqual({k: 'examples/system-d/' + v for k, v in fb.items()}, fa)

    def test_root_worker_config_for_the_deploy_button(self):
        import json, re
        text = (ROOT / 'wrangler.jsonc').read_text(encoding='utf-8')
        cfg = json.loads(re.sub(r'^\s*//.*$', '', text, flags=re.M))
        self.assertEqual(cfg['build']['command'], 'python3 -m kit build test.json -o web/src/plan.js')
        self.assertEqual(cfg['kv_namespaces'], [{'binding': 'RESP'}])        # no id: Cloudflare creates the store
        self.assertIn('ADMIN_KEY=', (ROOT / '.dev.vars.example').read_text(encoding='utf-8'))

    @unittest.skipUnless(shutil.which('node'), 'node not installed')
    def test_worker(self):
        files = sorted(str(f.relative_to(ROOT)) for f in (ROOT / 'tests/worker').glob('*.test.mjs'))   # Node 22: files, not a folder
        r = subprocess.run(['node', '--test', *files], cwd=ROOT, capture_output=True, text=True, encoding='utf-8', errors='replace',
                           timeout=300, env=dict(os.environ, PYTHON=sys.executable))
        self.assertEqual(r.returncode, 0, r.stdout[-4000:] + r.stderr[-2000:])

    def test_control_panel(self):
        import sys
        r = subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', 'tests'], cwd=ROOT / 'control-panel',
                           capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-3000:])

    @unittest.skipUnless(shutil.which('node') and (ROOT / 'node_modules/playwright-core').exists(),
                         'browser tests need `npm install` (playwright-core) and Chromium')
    def test_browser(self):
        files = sorted(str(f.relative_to(ROOT)) for f in (ROOT / 'tests/browser').glob('*.test.mjs'))
        r = subprocess.run(['node', '--test', *files], cwd=ROOT, capture_output=True, text=True, encoding='utf-8', errors='replace',
                           timeout=600, env=dict(os.environ, PYTHON=sys.executable))
        self.assertEqual(r.returncode, 0, r.stdout[-4000:] + r.stderr[-2000:])


if __name__ == '__main__':
    unittest.main()
