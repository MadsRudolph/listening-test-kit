"""The control panel's spoken cues come from the test's own cue folder ("cues" in the test file)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'control-panel'))
import control_panel as cp  # noqa: E402
import kit  # noqa: E402


class TestCues(unittest.TestCase):
    def tearDown(self):
        cp.use_plan(ROOT / 'examples/system-d/test.json')

    def test_every_cue_the_system_d_script_plays_exists(self):
        cp.use_plan(ROOT / 'test.json')
        self.assertEqual(cp.CUE_DIR, ROOT / 'examples/system-d/cues')
        steps_cues = {'a1', 'a2', 'a3', 'a4', 'b1', 'b2', 'b3', 'b4', 'cx', 'cy', 'd1', 'd2'}
        for c in steps_cues | {'r' + c for c in steps_cues} | {'end'}:
            self.assertIsNotNone(cp.Panel._cue_file(c), c)

    def test_the_session_script_only_asks_for_cues_that_exist(self):
        import json, subprocess
        plan = kit.build(kit.load(ROOT / 'test.json'), ROOT)
        js = (ROOT / 'control-panel/panel_steps.js').read_text(encoding='utf-8')
        out = subprocess.run(['node', '-e', f'''const m={{exports:{{}}}};new Function("module","globalThis",{json.dumps(js)})(m,{{}});
          const P={json.dumps(plan)};const s=new Set();for(const n of [1,2,3,4,5,6])for(const x of m.exports.steps(P,n,{{part_d:true}}))if(x.cue)s.add(x.cue);
          console.log(JSON.stringify([...s]))'''], capture_output=True, text=True, encoding='utf-8', errors='replace')
        if out.returncode:
            self.skipTest('node not available')
        cp.use_plan(ROOT / 'test.json')
        for c in json.loads(out.stdout):
            self.assertIsNotNone(cp.Panel._cue_file(c), c)
            self.assertIsNotNone(cp.Panel._cue_file('r' + c), 'r' + c)

    def test_a_test_without_cues_plays_none(self):
        cp.use_plan(ROOT / 'examples/crossover-demo/test.json')
        self.assertIsNone(cp.CUE_DIR)
        self.assertIsNone(cp.Panel._cue_file('a1'))

    def test_cue_names_cannot_leave_the_folder(self):
        cp.use_plan(ROOT / 'test.json')
        for bad in ('../a1', 'a1/../../x', 'A1', '', None, 'a', 'r', 'a1.wav'):
            self.assertIsNone(cp.Panel._cue_file(bad), bad)


if __name__ == '__main__':
    unittest.main()
