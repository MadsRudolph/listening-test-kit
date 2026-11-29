"""The app's launcher (app/launcher.py) and the panel extras it relies on: the user's folder, the carried programs on
the PATH, the admin key pasted in the page, and the JSON-only rule for the panel's POST requests. No network."""
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'app'))
sys.path.insert(0, str(ROOT / 'control-panel'))
import launcher as L  # noqa: E402
import control_panel as cp  # noqa: E402


class TestWorkspace(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.ws = self.tmp / 'Listening Test Kit'

    def test_first_run_copies_the_test_and_the_examples(self):
        L.prepare_workspace(self.ws)
        self.assertEqual((self.ws / 'test.json').read_bytes(), (ROOT / 'test.json').read_bytes())
        self.assertTrue((self.ws / 'examples' / 'system-d' / 'dsp' / 'MiniDSP_woofer_out1.txt').exists())
        self.assertTrue((self.ws / 'READ ME.txt').exists())

    def test_the_users_files_are_never_overwritten(self):
        L.prepare_workspace(self.ws)
        (self.ws / 'test.json').write_text('// mine', encoding='utf-8')
        mine = self.ws / 'examples' / 'system-d' / 'dsp' / 'MiniDSP_woofer_out1.txt'
        mine.write_text('edited', encoding='utf-8')
        gone = self.ws / 'examples' / 'system-d' / 'README.md'
        gone.unlink()
        L.prepare_workspace(self.ws)                       # the next start (or a newer app)
        self.assertEqual((self.ws / 'test.json').read_text(encoding='utf-8'), '// mine')
        self.assertEqual(mine.read_text(encoding='utf-8'), 'edited')
        self.assertTrue(gone.exists(), 'a missing example file comes back')

    def test_the_copied_test_works_from_the_users_folder(self):
        import kit
        L.prepare_workspace(self.ws)
        plan = kit.build(kit.load(self.ws / 'test.json'), self.ws)   # the filters and cues it points to are there
        self.assertEqual(plan['test']['title'], 'System D listening test')

    def test_documents_folder_exists(self):
        self.assertTrue(L.documents_dir().is_dir())


class TestCarriedPrograms(unittest.TestCase):
    def test_tools_go_first_on_the_path(self):
        b = Path(tempfile.mkdtemp())
        for d in ('tools/mpv.app/Contents/MacOS', 'tools/ffmpeg/bin'):
            (b / d).mkdir(parents=True)
        env = {'PATH': '/usr/bin'}
        dirs = L.add_tools_to_path(b, env)
        self.assertEqual(dirs, [str(b / 'tools/mpv.app/Contents/MacOS'), str(b / 'tools/ffmpeg/bin'), str(b / 'tools')])
        self.assertTrue(env['PATH'].startswith(dirs[0]) and env['PATH'].endswith('/usr/bin'))

    def test_no_tools_leaves_the_path(self):
        env = {'PATH': '/usr/bin'}
        self.assertEqual(L.add_tools_to_path(Path(tempfile.mkdtemp()), env), [])
        self.assertEqual(env['PATH'], '/usr/bin')


class TestAdminKey(unittest.TestCase):
    def test_saved_where_the_solo_round_reads_it(self):
        f = Path(tempfile.mkdtemp()) / 'ws' / 'admin-key.txt'
        with mock.patch.object(cp.SoloLink, 'KEY_FILE', f):
            msg = cp.save_admin_key('  abcDEF_123-abcDEF_123-xyz \n')
            self.assertIn(str(f), msg)
            self.assertEqual(f.read_text(encoding='utf-8').strip(), 'abcDEF_123-abcDEF_123-xyz')
            if os.name != 'nt':
                self.assertEqual(f.stat().st_mode & 0o777, 0o600)

    def test_rejects_what_is_not_a_key(self):
        f = Path(tempfile.mkdtemp()) / 'admin-key.txt'
        with mock.patch.object(cp.SoloLink, 'KEY_FILE', f):
            for bad in ('', 'short', 'has spaces in the middle of it', 'x' * 19, 'abc"; rm -rf /; "abcdefghij'):
                with self.assertRaises(ValueError):
                    cp.save_admin_key(bad)
            self.assertFalse(f.exists())


class TestPostNeedsJson(unittest.TestCase):
    """A web page on another site can send a 'simple' POST to 127.0.0.1 without asking; a JSON content type cannot
    be sent that way, so requiring it keeps other sites from driving the panel."""

    def test_plain_text_post_is_refused(self):
        class P:                                              # the handler never reaches the panel for a refused post
            pass
        srv = cp.LocalServer(('127.0.0.1', 0), cp.make_handler(P()))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            url = f'http://127.0.0.1:{srv.server_address[1]}/api/quit'
            req = urllib.request.Request(url, data=b'{}', method='POST', headers={'Content-Type': 'text/plain'})
            with self.assertRaises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(req, timeout=5)
            self.assertEqual(e.exception.code, 415)
            self.assertEqual(json.loads(e.exception.read())['error'], 'JSON only')
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == '__main__':
    unittest.main()
