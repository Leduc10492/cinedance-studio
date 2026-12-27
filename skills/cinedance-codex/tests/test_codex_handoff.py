#!/usr/bin/env python3
"""Unit tests for cinedance-codex/scripts/codex_handoff.py (standard library only)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(os.path.dirname(HERE), 'scripts', 'codex_handoff.py')


def run_cli(*args):
    return subprocess.run(
        [sys.executable, '-I', '-B', SCRIPT, *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


class TestCodexHandoff(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='cd_codex_test_')
        self.proj = os.path.realpath(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _write_project(self):
        with open(os.path.join(self.proj, '00-project.md'), 'w', encoding='utf-8') as f:
            f.write('# Test Project\n\nStyle: 35mm live action.\n')

    def test_missing_project_file_exits_2(self):
        r = run_cli('compile', self.proj, 'clip01', '--dry-run')
        self.assertEqual(r.returncode, 2)
        self.assertIn('00-project.md', r.stderr)

        r2 = run_cli('review', self.proj, '--dry-run')
        self.assertEqual(r2.returncode, 2)
        self.assertIn('00-project.md', r2.stderr)

    def test_compile_dry_run(self):
        self._write_project()
        r = run_cli('compile', self.proj, 'clip01', '--model', 'gpt-6.3', '--dry-run')
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(r.stdout)
        cmd = data['cmd']
        prompt = data['prompt']

        self.assertEqual(cmd[:2], ['codex', 'exec'])
        self.assertIn('--ephemeral', cmd)
        self.assertIn('--skip-git-repo-check', cmd)
        self.assertIn('-C', cmd)
        self.assertEqual(cmd[cmd.index('-C') + 1], self.proj)
        self.assertNotIn('--add-dir', cmd)
        self.assertEqual(cmd[cmd.index('-s') + 1], 'workspace-write')
        self.assertIn('--output-schema', cmd)
        self.assertIn('-m', cmd)
        self.assertEqual(cmd[cmd.index('-m') + 1], 'gpt-6.3')
        self.assertEqual(cmd[-1], '-')

        self.assertIn('00-project.md', prompt)
        self.assertIn('g40.py', prompt)
        self.assertIn('build', prompt)
        self.assertIn('clip01.json', prompt)

    def test_review_dry_run(self):
        self._write_project()
        r = run_cli('review', self.proj, '--clips', '1,3', '--fault', '第三段方向反了', '--dry-run')
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(r.stdout)
        cmd = data['cmd']
        prompt = data['prompt']

        self.assertEqual(cmd[:2], ['codex', 'exec'])
        self.assertIn('--ephemeral', cmd)
        self.assertIn('--skip-git-repo-check', cmd)
        self.assertNotIn('-m', cmd)
        self.assertIn('director reviewer', prompt.lower())
        self.assertIn('1,3', prompt)
        self.assertIn('第三段方向反了', prompt)
        self.assertEqual(os.path.join(self.proj, 'review.md'), data['report'])
        self.assertNotIn('--add-dir', cmd)
        self.assertEqual(cmd[cmd.index('-s') + 1], 'read-only')
        self.assertNotIn(self.proj, prompt)


if __name__ == '__main__':
    unittest.main()
