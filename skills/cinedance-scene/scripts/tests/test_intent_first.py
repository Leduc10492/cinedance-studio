#!/usr/bin/env python3
"""Local patch if1 (intent first): a hand-written prompt carried through pass mode (standard library only; the builds
run in a temporary folder).

    python3 -I scripts/tests/test_intent_first.py

1. Under `rewrite: advise` with no `cast`, the built prompt is the brief as written: a centre word, a "no X" phrase,
   a simile and the space in "10 秒" all stay, and each rewrite the engine would make is an ADVICE line that names only
   the words it would change. One thing is reworded: a camera noun (机位, 摄影机) becomes the view word (视点, 画面),
   counted in the report line CAMERA WORDS; `keep: ["F-DRAW"]` leaves the camera nouns too.
2. The pictures to attach are the @tags of the brief in the order it first names them.
3. The settings count the shots and cuts the brief declares.
4. `rewrite: fix` still rewrites the same brief (the shipped behaviour)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.environ.get('SPW_SCRIPTS') or os.path.dirname(HERE)

BRIEF = """Style：二维手绘动画。

一段10 秒、没有对白的短片，2个镜头。 @cat 趴在沙发靠背上， @girl 站在小凳上。

参考图：
@cat ：橘白流浪猫。
@girl ：年轻女邻居。
@yard_night ：夏夜的院子。

镜头：
镜头1（0–5 秒）：从猫背后的固定机位看过去，摄影机不动。 @cat 的背影在画面正中。3 秒时灯亮了。
镜头2（5–10 秒）：机位切到猫脸正前方。没有人说话。猫开心地抬起头，像延时摄影一样。

1:1，10 秒，2个镜头，在5 秒硬切。"""


def build(rewrite, keep=None):
    d = tempfile.mkdtemp(prefix='if1_')
    spec = {'id': 'if1', 'mode': 'pass', 'aspect': '1:1', 'dur': 10, 'lang': 'zh', 'rewrite': rewrite, 'brief': BRIEF,
            'elements': ['@cat', '@girl', '@yard_night']}
    if keep:
        spec['keep'] = keep
    with open(os.path.join(d, 'if1.json'), 'w', encoding='utf-8') as f:
        json.dump(spec, f, ensure_ascii=False)
    env = dict(os.environ)
    env.pop('SCENE_REWRITE', None)
    r = subprocess.run([sys.executable, '-I', '-B', os.path.join(SCRIPTS, 'g40.py'), 'build', 'if1.json', '--fresh'],
                       cwd=d, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = {}
    for ext in ('prompt.txt', 'refs.txt', 'report.txt', 'settings.json', 'shots.md'):
        with open(os.path.join(d, 'out', 'if1.' + ext), encoding='utf-8') as f:
            out[ext] = f.read()
    return r.returncode, out


class PassAsWritten(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.code, cls.out = build('advise')

    def test_built_is_the_brief(self):
        self.assertEqual(self.code, 0)
        self.assertEqual(self.out['prompt.txt'].strip('\n'), BRIEF.replace('机位', '视点').replace('摄影机', '画面'))

    def test_camera_words_are_counted(self):
        line = [ln for ln in self.out['report.txt'].split('\n') if ln.startswith('CAMERA WORDS')]
        self.assertEqual(len(line), 1)
        self.assertIn('CAMERA WORDS (3)', line[0])
        self.assertIn('机位 → 视点 ×2', line[0])
        self.assertIn('摄影机 → 画面', line[0])

    def test_keep_leaves_the_camera_words(self):
        code, out = build('advise', keep=['F-DRAW'])
        self.assertEqual(code, 0)
        self.assertEqual(out['prompt.txt'].strip('\n'), BRIEF)
        self.assertNotIn('CAMERA WORDS', out['report.txt'])

    def test_advice_names_the_changed_words(self):
        rep = self.out['report.txt']
        self.assertIn('KEPT AS WRITTEN', rep)
        for code in ('F-CENTRE', 'F-NEG', 'F-SIMILE'):
            self.assertIn('ADVICE ' + code, rep)
        self.assertNotIn('ADVICE F-DRAW', rep)
        for line in rep.split('\n'):
            if line.strip().startswith('ADVICE') and 'brief:' in line:
                self.assertNotIn('镜头1（', line)     # the words, not the whole line twice
                self.assertNotIn('镜头2（', line)

    def test_references_in_brief_order(self):
        tags = [ln.split()[1] for ln in self.out['refs.txt'].split('\n')[1:] if ln.strip()]
        self.assertEqual(tags, ['@cat', '@girl', '@yard_night'])

    def test_settings_count_the_brief_shots(self):
        st = json.loads(self.out['settings.json'])
        self.assertEqual(st['shots'], 2)
        self.assertEqual(st['cuts'], [5])


    def test_shot_list_has_the_brief_shots(self):
        rows = [ln for ln in self.out['shots.md'].split('\n') if ln.startswith('| 1 |') or ln.startswith('| 2 |')]
        self.assertEqual(len(rows), 2)
        self.assertIn('2 shot(s)', self.out['shots.md'])
        self.assertIn('| 2 | 5–10 |', rows[1])
        self.assertIn('@cat', rows[0])


class FixStillRewrites(unittest.TestCase):

    def test_fix_mode(self):
        code, out = build('fix')
        self.assertEqual(code, 0)
        self.assertNotIn('机位', out['prompt.txt'])
        self.assertNotIn('10 秒', out['prompt.txt'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
