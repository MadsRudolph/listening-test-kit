"""kit deploy / results / setup-pc, with wrangler and the network replaced by stand-ins (no Cloudflare account)."""
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from kit import deploy as Dp
from kit import setup_pc as Sp

ROOT = Path(__file__).resolve().parent.parent
TEST = ROOT / 'examples/crossover-demo/test.json'


class FakeWrangler:
    """Records every wrangler call and answers like Cloudflare would."""

    def __init__(self, existing=None):
        self.calls, self.kv = [], dict(existing or {})

    def __call__(self, cmd, cwd=None, input=None):
        args = cmd[3:]
        self.calls.append((args, cwd, input))
        if args[:3] == ['kv', 'namespace', 'list']:
            return json.dumps([{'id': i, 'title': t} for t, i in self.kv.items()])
        if args[:3] == ['kv', 'namespace', 'create']:
            self.kv[args[3]] = 'f' * 32
            return 'created'
        if args[:1] == ['deploy']:
            return 'Uploaded unit-test-kit\nDeployed unit-test-kit triggers\n  https://unit-test-kit.course.workers.dev\n'
        return ''


class TestDeploy(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = mock.patch.object(Dp, 'STATE', Path(self.tmp.name) / 'deployments')
        self.p.start()
        self.log = []

    def tearDown(self):
        self.p.stop()
        self.tmp.cleanup()
        shutil.rmtree(ROOT / 'build' / 'unit-test-kit', ignore_errors=True)

    def deploy(self, w, **kw):
        return Dp.deploy(TEST, 'unit-test-kit', runner=w, log=self.log.append, **kw)

    def test_first_deploy_creates_store_deploys_then_sets_key(self):
        w = FakeWrangler()
        r = self.deploy(w)
        self.assertEqual(r['url'], 'https://unit-test-kit.course.workers.dev')
        steps = [c[0][:3] for c in w.calls]
        self.assertEqual(steps, [['kv', 'namespace', 'list'], ['kv', 'namespace', 'create'], ['kv', 'namespace', 'list'],
                                 ['deploy'], ['secret', 'put', 'ADMIN_KEY']])
        key = (Dp.STATE / 'unit-test-kit.admin-key').read_text().strip()
        self.assertGreaterEqual(len(key), 30)
        self.assertEqual(w.calls[-1][2], key + '\n')                  # the key goes in on stdin, never on the command line
        self.assertNotIn(key, ' '.join(' '.join(c[0]) for c in w.calls))
        self.assertEqual(oct((Dp.STATE / 'unit-test-kit.admin-key').stat().st_mode & 0o777), '0o600')
        cfg = json.loads((ROOT / 'build/unit-test-kit/wrangler.jsonc').read_text())
        self.assertEqual(cfg['kv_namespaces'][0]['id'], 'f' * 32)
        self.assertTrue(cfg['workers_dev'])
        self.assertIn('SoloRoom', json.dumps(cfg))
        plan_js = (ROOT / 'build/unit-test-kit/src/plan.js').read_text()
        self.assertIn('Crossover type and tweeter level', plan_js)
        self.assertTrue(any('"server" is not set' in l for l in self.log))   # tells the group to set it

    def test_second_deploy_reuses_store_and_key(self):
        w = FakeWrangler()
        self.deploy(w)
        key = (Dp.STATE / 'unit-test-kit.admin-key').read_text()
        w2 = FakeWrangler(w.kv)
        self.deploy(w2)
        self.assertNotIn(['kv', 'namespace', 'create'], [c[0][:3] for c in w2.calls])
        self.assertEqual((Dp.STATE / 'unit-test-kit.admin-key').read_text(), key)

    def test_custom_domain(self):
        w = FakeWrangler()
        r = self.deploy(w, domain='listening.example.org')
        cfg = json.loads((ROOT / 'build/unit-test-kit/wrangler.jsonc').read_text())
        self.assertEqual(cfg['routes'], [{'pattern': 'listening.example.org', 'custom_domain': True}])
        self.assertFalse(cfg['workers_dev'])
        self.assertEqual(r['url'], 'https://listening.example.org')

    def test_dry_run_creates_and_uploads_nothing(self):
        w = FakeWrangler()
        self.deploy(w, dry_run=True)
        self.assertEqual([c[0][:2] for c in w.calls], [['deploy', '--dry-run']])
        self.assertFalse((Dp.STATE / 'unit-test-kit.admin-key').exists())

    def test_refuses_bad_names_and_broken_tests(self):
        for bad in ('ab', 'System-D', 'x_y', '-abc', 'abc-'):
            with self.assertRaises(Dp.DeployError):
                Dp.deploy(TEST, bad, runner=FakeWrangler(), log=self.log.append)
        broken = Path(self.tmp.name) / 'broken.json'
        broken.write_text(json.dumps({'kit': 1}))
        with self.assertRaises(Dp.DeployError) as e:
            Dp.deploy(broken, 'unit-test-kit', runner=FakeWrangler(), log=self.log.append)
        self.assertIn('has problems', str(e.exception))

    def test_undeploy_deletes_worker_store_and_key(self):
        w = FakeWrangler()
        self.deploy(w)
        w2 = FakeWrangler()
        Dp.undeploy('unit-test-kit', runner=w2, log=self.log.append)
        self.assertEqual([c[0][:2] for c in w2.calls], [['delete', 'unit-test-kit'], ['kv', 'namespace']])
        self.assertIn('-y', w2.calls[1][0])
        self.assertFalse((Dp.STATE / 'unit-test-kit.admin-key').exists())
        with self.assertRaises(Dp.DeployError):
            Dp.undeploy('unit-test-kit', runner=w2, log=self.log.append)

    def test_results_download_uses_the_key(self):
        self.deploy(FakeWrangler())
        seen = {}

        def opener(req, timeout):
            seen['url'] = req.full_url
            return io.BytesIO(b'listener,session\n')
        out = Path(self.tmp.name) / 'r.csv'
        Dp.results('unit-test-kit', out, opener=opener)
        key = (Dp.STATE / 'unit-test-kit.admin-key').read_text().strip()
        self.assertEqual(seen['url'], f'https://unit-test-kit.course.workers.dev/results.csv?key={key}')
        self.assertEqual(out.read_text(), 'listener,session\n')
        with self.assertRaises(Dp.DeployError):
            Dp.results('never-deployed', out, opener=opener)


class TestSetupPc(unittest.TestCase):
    def test_reports_missing_tools_and_the_install_command(self):
        log = []
        missing = Sp.check(minidsp=True, which=lambda t: None if t in ('mpv', 'minidsp', 'busctl') else '/usr/bin/' + t, log=log.append)
        self.assertEqual(missing, ['mpv', 'minidsp'])                 # busctl is optional
        text = '\n'.join(log)
        self.assertIn('NO  mpv', text)
        self.assertIn('setup_minidsp.sh --udev', text)

    def test_ready(self):
        log = []
        self.assertEqual(Sp.check(which=lambda t: '/usr/bin/' + t, log=log.append), [])
        self.assertIn('Ready.', log[-1])


if __name__ == '__main__':
    unittest.main()
