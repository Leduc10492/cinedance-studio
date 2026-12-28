"""Three.js bridge, data isolation and reversible camera edits (no browser required)."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parents[1]
SCENE = HERE.parent / "cinedance-scene"
PREVIEW = HERE / "scripts/previz_build.py"


class TestThree(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.root = Path(cls.directory.name)
        cls.spec = cls.root / "demo.json"
        cls.spec.write_bytes((SCENE / "examples/worked_kitchen.json").read_bytes())
        subprocess.run(
            [sys.executable, "-IB", str(SCENE / "scripts/g40.py"), "build", str(cls.spec)],
            capture_output=True,
            check=True,
        )
        cls.original = cls.spec.read_bytes()

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()

    def run_preview(self, *options, success=True, spec=None):
        folder = self.root / self._testMethodName
        result = subprocess.run(
            [
                sys.executable,
                "-IB",
                str(PREVIEW),
                str(spec or self.spec),
                "--out",
                str(folder),
                *map(str, options),
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0 if success else 2, result.stderr)
        if not success:
            self.assertNotIn("Traceback", result.stderr)
        return folder / "worked_kitchen"

    def test_standalone_and_motion(self):
        dest = self.run_preview()
        stage = json.loads(dest.with_suffix(".stage.json").read_text())
        self.assertEqual([s["id"] for s in stage["shots"]], ["s01", "s02", "s03", "s04"])
        self.assertEqual(stage["shots"][0]["cam"]["a"]["p"], [-1.5, 2.2, -2.5])
        self.assertEqual(stage["frame"]["fps"], 24)
        self.assertTrue(any(s["follow"] for s in stage["shots"]))
        self.assertFalse(stage["actors"]["@marta"][0][4])
        self.assertTrue(stage["actors"]["@marta"][-1][4])
        self.assertIn("worked_kitchen.3d.html", dest.with_suffix(".previz.html").read_text())
        page = dest.with_suffix(".3d.html").read_text()
        self.assertNotIn("cdn.jsdelivr.net", page)
        self.assertNotIn("@@IMPORTS@@", page)
        self.assertIn("data:text/javascript;base64,", page)
        self.assertNotIn("雨停以前", page)

    def test_plan_only(self):
        dest = self.run_preview("--plan-only")
        self.assertFalse(dest.with_suffix(".3d.html").exists())
        self.assertTrue(dest.with_suffix(".action.json").exists())
        self.run_preview("--plan-only", "--movie", success=False)

    def test_stale_and_unsafe_inputs(self):
        edited = self.root / "other.json"
        spec = json.loads(self.original)
        spec["dur"] += 1
        edited.write_text(json.dumps(spec))
        self.run_preview(spec=edited, success=False)
        for obj in [{"actors": {"@unknown": {}}}, {"clip": "wrong"}, {"cameras": {"2": {"from": [0, 1]}}}]:
            d = self.root / "invalid.json"
            d.write_text(json.dumps(obj))
            self.run_preview("--performance", d, success=False)
        self.run_preview("--res", "333x223", "--movie", success=False)

    def test_edits_roundtrip(self):
        dest = self.run_preview()
        stage = json.loads(dest.with_suffix(".stage.json").read_text())
        path = self.root / "changes.json"
        pose = dict(p=[1, 1.4, 2], t=[0, 1.5, 0], fov=30, roll=0)
        cam = dict(a=pose, b=pose, path="line", ease="linear")
        edits = dict(source=stage["source"], shots={"s04": dict(cam=cam)})
        path.write_text(json.dumps(edits))
        revision = self.root / "revision"
        self.run_preview("--edits", path, "--revision", revision)
        updated = json.loads(dest.with_suffix(".stage.json").read_text())
        self.assertEqual(updated["edits"], edits)
        self.assertEqual(
            json.loads((revision / "performance.json").read_text())["cameras"]["4"]["pose"], cam
        )
        self.assertEqual(self.spec.read_bytes(), self.original)
        self.run_preview("--edits", path, "--revision", revision, success=False)
        edits["source"] = "stale"
        path.write_text(json.dumps(edits))
        self.run_preview("--edits", path, success=False)


if __name__ == "__main__":
    unittest.main()
