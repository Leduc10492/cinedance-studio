#!/usr/bin/env python3
"""Integration tests for cinedance-previz/scripts/previz_build.py (including real Blender 5.2 render)."""
import json
import os
import py_compile
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN_ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
PREVIZ_SCRIPT = os.path.join(os.path.dirname(HERE), 'scripts', 'previz_build.py')
SCENE_SCRIPTS = os.path.join(PLUGIN_ROOT, 'skills', 'cinedance-scene', 'scripts')
EXAMPLES = os.path.join(PLUGIN_ROOT, 'skills', 'cinedance-scene', 'examples')


class TestPrevizBuild(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix='cd_previz_test_')
        cls.spec_path = os.path.join(cls.tmp.name, 'worked_kitchen.json')
        shutil.copy2(os.path.join(EXAMPLES, 'worked_kitchen.json'), cls.spec_path)
        g40 = os.path.join(SCENE_SCRIPTS, 'g40.py')
        r = subprocess.run(
            [sys.executable, '-I', '-B', g40, 'build', cls.spec_path, '--fresh'],
            cwd=cls.tmp.name,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        assert r.returncode == 0, r.stdout
        cls.out_dir = os.path.join(cls.tmp.name, 'out', 'previz')

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_svg_and_script_outputs(self):
        r = subprocess.run(
            [sys.executable, '-I', '-B', PREVIZ_SCRIPT, self.spec_path],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        self.assertEqual(r.returncode, 0, r.stderr)

        plan_svg = os.path.join(self.out_dir, 'worked_kitchen.plan.svg')
        board_svg = os.path.join(self.out_dir, 'worked_kitchen.board.svg')
        wb_py = os.path.join(self.out_dir, 'worked_kitchen.whitebox.py')
        html_path = os.path.join(self.out_dir, 'worked_kitchen.previz.html')

        for p in (plan_svg, board_svg, wb_py, html_path):
            self.assertTrue(os.path.isfile(p), f'missing {p}')

        with open(plan_svg, encoding='utf-8') as f:
            plan_txt = f.read()
        ET.fromstring(plan_txt)
        for token in ('@abel', '@marta', 'C (', 'E ('):
            self.assertIn(token, plan_txt)

        with open(board_svg, encoding='utf-8') as f:
            board_txt = f.read()
        ET.fromstring(board_txt)
        for n in range(1, 5):
            self.assertIn(f'Shot {n} ', board_txt)

        py_compile.compile(wb_py, doraise=True)

        with open(html_path, encoding='utf-8') as f:
            html_txt = f.read()
        self.assertIn('worked_kitchen.plan.svg', html_txt)
        self.assertIn('worked_kitchen.board.svg', html_txt)

    def test_blender_whitebox_render(self):
        r = subprocess.run(
            [sys.executable, '-I', '-B', PREVIZ_SCRIPT, self.spec_path, '--blender', '--res', '320x180'],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        self.assertEqual(r.returncode, 0, f'STDOUT:\n{r.stdout}\nSTDERR:\n{r.stderr}')

        expected = ['worked_kitchen_overview.png'] + [f'worked_kitchen_shot{n:02d}.png' for n in range(1, 5)]
        for fn in expected:
            p = os.path.join(self.out_dir, fn)
            self.assertTrue(os.path.isfile(p), f'missing {p}')
            size = os.path.getsize(p)
            self.assertGreater(size, 2000, f'render too small ({size} bytes): {p}')
            with open(p, 'rb') as f:
                self.assertEqual(f.read(8), b'\x89PNG\r\n\x1a\n', f'not a PNG: {p}')

        with open(os.path.join(self.out_dir, 'worked_kitchen.previz.html'), encoding='utf-8') as f:
            html_txt = f.read()
        for fn in expected:
            self.assertIn(fn, html_txt)


if __name__ == '__main__':
    unittest.main()
