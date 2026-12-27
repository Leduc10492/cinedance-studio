#!/usr/bin/env python3
"""Tests of the 1.6.2 rules (22.11: the faces in the fight; standard library only).

    python3 -I -B tests/test_sizes_1_6_2_22_11.py

On copies of examples/garage_trap.cards.json (clean under 1.6.2: 8 shots in 18 s, a jab to the chin in card 1, the
peak palm heel under the chin in card 5, the crash into the van in card 6, a 2 s `listen` card close on @tomas in card 7).
Each rule is checked both ways: it acts where it should (FIRES) and stays quiet where it should not (QUIET).
1. a blow to the head plays `close` by default, with `force.on` the receiver; body blows and grabs `chest`, blows low on
   the body `medium`, kicks and hits on the place `full`; a card's `frame` or `force.size` wins;
2. the 30 % rule (K-SIZE) counts `close` and `tight` only;
3. CHECK K-AFTERFACE: the fight ends on a fall, a throw or a hit on the place and no later shot holds that face close;
4. CHECK K-GUARD: a shot's first event (the read, a step, a grab, a blow) over 0.6 s after its cut;
5. the spec carries `close_word` ("texie" unless the cards set it).
FB_SCRIPTS=<a scripts folder> runs the same tests against another copy of the scripts (1.6.1 fails the FIRES cases)."""
import copy
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ['SCENE_REWRITE'] = 'fix'     # 1.2.5: these suites check the rules as FIXes; test_advise_1_2_5.py checks ADVICE
SKILL = os.path.dirname(HERE)
SCRIPTS = os.environ.get('FB_SCRIPTS') or os.path.join(SKILL, 'scripts')
EX = os.path.join(SKILL, 'examples')
JAB, GRAB, PEAK, CRASH, LISTEN = 1, 2, 5, 6, 7     # garage_trap cards


def base():
    with open(os.path.join(EX, 'garage_trap.cards.json'), encoding='utf-8') as f:
        return json.load(f)


def slow_reads(s):
    """the garage cards with the reads of cards 0, 1 and 5 back at +1.0 / +0.8 / +0.8 s after their cuts (the example
    itself opens them by +0.5 s since the K-GUARD review, 22.11)."""
    s['exchanges'][0]['read'][0] = 1.0
    s['exchanges'][JAB]['read'][0] = 2.8
    s['exchanges'][PEAK]['read'][0] = 11.8
    return s


def no_listen(s):
    """the cards without the 1.6.2 listen card (7 shots in 16 s, as in 1.6.1); card 0 played close keeps K-SIZE clean."""
    s['exchanges'] = [c for c in s['exchanges'] if c.get('type') != 'listen']
    s['dur'] = sum(c['t'] for c in s['exchanges'])
    s['exchanges'][0]['frame'] = 'close'
    return s


def lines(out, head):
    return [ln for ln in out.splitlines() if ln.startswith(head)]


class Sizes162(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix='fight_162_')

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_fb(self, spec, *args):
        p = os.path.join(self.tmp, 'cards.json')
        with open(p, 'w', encoding='utf-8') as f:
            json.dump(spec, f, ensure_ascii=False)
        r = subprocess.run([sys.executable, '-I', '-B', os.path.join(SCRIPTS, 'fight_build.py'), p] + list(args),
                           capture_output=True, text=True, cwd=SKILL)
        return r.returncode, r.stdout + r.stderr

    def built(self, spec):
        out = os.path.join(self.tmp, 'out.json')
        code, log = self.run_fb(spec, '--out', out)
        self.assertEqual(code, 0, log)
        with open(out, encoding='utf-8') as f:
            return json.load(f), log

    # ---------------------------------------------------------------- 1. the size of a blow to the head

    # FIRES: the jab to the chin plays close and frames @tomas, the one it lands on; the peak stays close
    def test_fires_head_close(self):
        b, log = self.built(base())
        self.assertEqual(b['beats'][JAB]['force'].get('size'), 'close', b['beats'][JAB])
        self.assertEqual(b['beats'][JAB]['force'].get('on'), '@tomas')
        self.assertEqual(b['beats'][PEAK]['force'].get('size'), 'close')
        for on, size in ((['jaw', '下巴'], 'close'), (['the side of his face', '他的侧脸'], 'close'),
                         (['temple', '太阳穴'], 'close'), (['nose', '鼻子'], 'close'), (['head', '头'], 'close')):
            s = base()
            s['exchanges'][JAB]['blows'][-1]['on'] = on
            b, log = self.built(s)
            self.assertEqual(b['beats'][JAB]['force'].get('size'), size, (on, b['beats'][JAB]['force']))
            self.assertEqual(b['beats'][JAB]['force'].get('on'), '@tomas', on)

    # QUIET: a body blow and a grab stay chest (no `on`), a blow low on the body medium, the crash full; a card's own
    # `frame` and `force.size` win over the head default (card 0 played close keeps K-SIZE clean)
    def test_quiet_other_sizes(self):
        def base0():
            s = base()
            s['exchanges'][0]['frame'] = 'close'
            return s
        for on, size in ((['ribs', '肋部'], 'chest'), (['chest', '胸口'], 'chest'), (['belly', '肚子'], 'medium'),
                         (['thigh', '大腿'], 'medium')):
            s = base0()
            s['exchanges'][JAB]['blows'][-1]['on'] = on
            b, log = self.built(s)
            self.assertEqual(b['beats'][JAB]['force'].get('size'), size, (on, b['beats'][JAB]['force']))
            self.assertNotIn('on', b['beats'][JAB]['force'], on)
        b, _ = self.built(base())
        self.assertEqual(b['beats'][GRAB]['force'].get('size'), 'chest')
        self.assertNotIn('on', b['beats'][GRAB]['force'])
        self.assertEqual(b['beats'][CRASH]['force'].get('size'), 'full')
        s = base0()
        s['exchanges'][JAB]['frame'] = 'chest'
        b, _ = self.built(s)
        self.assertEqual(b['beats'][JAB]['force'].get('size'), 'chest')
        self.assertNotIn('on', b['beats'][JAB]['force'])
        s = base0()
        s['exchanges'][JAB]['force'] = {'size': 'medium'}
        b, _ = self.built(s)
        self.assertEqual(b['beats'][JAB]['force'].get('size'), 'medium')

    # the head words in both languages; a weapon, a guard or a hand named with a head word, a guard at head height and
    # the Chinese words with 头 or 眼 that are no head are not
    def test_head_words(self):
        spec = importlib.util.spec_from_file_location('fight_build_162', os.path.join(SCRIPTS, 'fight_build.py'))
        fb = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fb)
        if not hasattr(fb, 'head_blow'):
            self.fail('no head_blow in %s' % SCRIPTS)
        for on in (('chin', None), ('jaw', '下巴'), ('cheekbone', None), ('eye socket', None), ('upper side', '太阳穴'),
                   ('the far side', '他的头'), ('mouth', '嘴'), ('the side of his face', None), ('the back of his head', None),
                   ('jawbone', None), ('teeth', None), ('the side', '下巴的侧面'), ('x', '面部'), ('x', '腮帮子'),
                   ('下巴', None)):
            self.assertTrue(fb.head_blow({}, {'on': on}, 'x'), on)
        for on in (('shoulder', '肩头'), ('fist', '拳头'), ('knee', '膝头'), ('ribs', '肋部'), ('chest', '胸口'),
                   ('the staff head', None), ('the head of his staff', '他的棍头'), ('the face of the shield', None),
                   ('the axe head', None), ('guard at head height', None), ('raised forearms in front of his face', '他脸前的前臂'),
                   ('gloves at his temples', None), ('hand at eye level', None), ('navel', '肚脐眼'), ('x', '眼前的护臂'),
                   (None, None)):
            self.assertFalse(fb.head_blow({}, {'on': on}, 'x'), on)
        # the card's `part` is read before the blow's target
        self.assertTrue(fb.head_blow({'part': ['jaw', '下巴']}, {'on': ('ribs', '肋部')}, 'x'))
        self.assertFalse(fb.head_blow({'part': ['ribs', '肋部']}, {'on': ('jaw', '下巴')}, 'x'))

    # ---------------------------------------------------------------- 2. the 30 % counts close and tight only

    # FIRES: 1 close shot of 7 with five chest shots (1.6.1: 6 of 7 chest or closer, clean); an `insert` does not count
    def test_fires_size_close_only(self):
        s = no_listen(base())
        s['exchanges'][0]['frame'] = 'chest'
        s['exchanges'][JAB]['frame'] = 'chest'
        code, out = self.run_fb(s, '--check')
        self.assertEqual(code, 2, out)
        self.assertIn('FIX K-SIZE exchanges: 1 of 7 shots close or tight', out)
        s = base()
        s['exchanges'][LISTEN]['frame'] = 'insert'
        code, out = self.run_fb(s, '--check')
        self.assertIn('FIX K-SIZE exchanges: 2 of 8 shots close or tight', out)

    # QUIET: the example: 3 of 8 shots close (the jab to the chin, the peak, the listen card)
    def test_quiet_size(self):
        code, out = self.run_fb(base(), '--check')
        self.assertEqual(code, 0, out)
        self.assertNotIn('K-SIZE', out)

    # ---------------------------------------------------------------- 3. CHECK K-AFTERFACE

    # FIRES: the fight ends on the crash into the van and no later shot holds @tomas close (exit 0: advice)
    def test_fires_afterface(self):
        code, out = self.run_fb(no_listen(base()), '--check')
        self.assertEqual(code, 0, out)
        self.assertEqual(len(lines(out, 'CHECK K-AFTERFACE')), 1, out)
        self.assertIn('CHECK K-AFTERFACE exchanges[6]: the fight ends on a hit on the place', out)
        self.assertIn("@tomas's face", out)
        # the CHECK lines come before the NOTE lines
        heads = [ln.split(' ')[0] for ln in out.splitlines()[1:] if ln[:4] in ('CHEC', 'NOTE')]
        self.assertEqual(heads, sorted(heads))
        # the listen card on the other face does not answer it
        s = base()
        s['exchanges'][LISTEN].update({'attacker': '@mei', 'receiver': '@tomas'})
        code, out = self.run_fb(s, '--check')
        self.assertIn('CHECK K-AFTERFACE exchanges[6]', out)
        # a crash card written from the striker (`attacker` @tomas is the one who hits the van, as in the tannery cards):
        # the one in the `env` text is the one who fell
        s = no_listen(base())
        s['exchanges'][CRASH].update({'attacker': '@tomas', 'receiver': '@mei'})
        code, out = self.run_fb(s, '--check')
        self.assertIn("@tomas's face", out)
        # the `env` text names the striker first: the one she drives into the van is the one who fell
        drive = [15.0, '@mei drives @tomas two steps back and his back thuds into the side of the grey van, and its wing '
                 'mirror shakes', '@mei 把 @tomas 往后逼退两步，他的后背撞上灰色面包车的侧面，后视镜跟着晃动']
        s = no_listen(base())
        s['exchanges'][CRASH]['env'] = drive
        code, out = self.run_fb(s, '--check')
        self.assertIn("@tomas's face", out)
        s = base()
        s['exchanges'][CRASH]['env'] = drive
        code, out = self.run_fb(s, '--check')
        self.assertNotIn('K-AFTERFACE', out)
        # a fall in the reaction of the last blow (a full shot, its fall in the blow's own card)
        s = no_listen(base())
        del s['exchanges'][CRASH]
        s['dur'] -= 2
        s['exchanges'][PEAK].pop('peak')
        s['exchanges'][PEAK]['power'] = 'firm'
        s['exchanges'][PEAK]['reaction'] = ["his hand opens and he drops to one knee on the concrete",
                                            '他的手松开了，单膝跪倒在水泥地上']
        code, out = self.run_fb(s, '--check')
        self.assertIn('FIX K-FALL', out)           # this fall has no shot of 2 contacts: the CHECK prints with the FIXes
        self.assertIn('CHECK K-AFTERFACE exchanges[5]: the fight ends on a fall', out)

    # QUIET: the listen card close on @tomas after the crash; a fight that ends on a blow with no fall; pad work
    def test_quiet_afterface(self):
        code, out = self.run_fb(base(), '--check')
        self.assertNotIn('K-AFTERFACE', out)
        s = no_listen(base())
        del s['exchanges'][CRASH]
        s['dur'] -= 2
        s['exchanges'][3]['env'][1:] = ['she wrenches her arm back and her shoulder thuds against the door of the white car',
                                        '她把胳膊往回一拽，肩膀撞在白色轿车的车门上']
        code, out = self.run_fb(s, '--check')
        self.assertNotIn('K-AFTERFACE', out)          # ends on the peak palm heel, close on @tomas, no fall
        s = no_listen(base())
        s['pads'] = True
        s.pop('stunt', None)
        code, out = self.run_fb(s, '--check')
        self.assertNotIn('K-AFTERFACE', out)

    # ---------------------------------------------------------------- 4. CHECK K-GUARD

    # FIRES: the read 0.8 s after the cut is the first event of the jab card; the first card's read at 1.0 s; exit 0
    def test_fires_guard(self):
        code, out = self.run_fb(slow_reads(base()), '--check')
        self.assertEqual(code, 0, out)
        g = lines(out, 'CHECK K-GUARD')
        self.assertEqual([ln.split(':')[0] for ln in g],
                         ['CHECK K-GUARD exchanges[0]', 'CHECK K-GUARD exchanges[1]', 'CHECK K-GUARD exchanges[5]'], out)
        self.assertIn('its first event (the read at 2.8 s) comes 0.8 s after its cut at 2.0 s', out)
        # with no read (a FIX K-TASK too), the first event is the contact; in a card of `blows`, the first one
        s = slow_reads(base())
        del s['exchanges'][PEAK]['read']
        del s['exchanges'][JAB]['read']
        code, out = self.run_fb(s, '--check')
        self.assertIn('FIX K-TASK', out)
        self.assertIn('its first event (the contact at 12.2 s) comes 1.2 s after its cut at 11.0 s', out)
        self.assertIn('its first event (blows[0] at 3.0 s) comes 1.0 s after its cut at 2.0 s', out)
        # a move with no `t1` that starts before the cut runs 1 s, so it still moves at the cut; a list in `who` is no
        # person of the shot (and no crash)
        how = {'en': 'one short step in off the back foot', 'zh': '后脚蹬地往前一小步'}
        s = slow_reads(base())
        s['blocking']['moves'] = [{'who': '@mei', 'to': 'tomas', 't0': 1.5, 'how': how}]
        code, out = self.run_fb(s, '--check')
        self.assertNotIn('K-GUARD exchanges[1]', out)
        s['blocking']['moves'] = [{'who': ['@mei', '@tomas'], 'to': 'mei', 't0': 2.2, 't1': 2.6, 'how': how}]
        code, out = self.run_fb(s, '--check')
        self.assertNotIn('Traceback', out)
        self.assertIn('K-GUARD exchanges[1]', out)

    # QUIET: the read by +0.6 s; a step of the pair from +0.2 s; a step running through the cut; a step by `beat`; the
    # crash card (only a hit on the place) and the listen card are not read
    def test_quiet_guard(self):
        s = slow_reads(base())
        s['exchanges'][JAB]['read'][0] = 2.6
        code, out = self.run_fb(s, '--check')
        self.assertNotIn('K-GUARD exchanges[1]', out)
        how = {'en': 'one short step in off the back foot', 'zh': '后脚蹬地往前一小步'}
        for mv in ({'who': '@mei', 'to': 'mei', 't0': 2.2, 't1': 2.6, 'how': how},
                   {'who': '@tomas', 'to': 'tomas', 't0': 1.7, 't1': 2.4, 'how': how},
                   {'who': '@mei', 'to': 'mei', 'beat': JAB, 'how': how}):
            s = slow_reads(base())
            s['blocking']['moves'] = [mv]
            code, out = self.run_fb(s, '--check')
            self.assertEqual(code, 0, out)
            self.assertNotIn('K-GUARD exchanges[1]', out, mv)
            self.assertIn('K-GUARD exchanges[5]', out, mv)
        # a step that ends at the cut, or starts after +0.6 s, does not count
        for mv in ({'who': '@mei', 'to': 'mei', 't0': 1.5, 't1': 2.0, 'how': how},
                   {'who': '@mei', 'to': 'mei', 't0': 2.7, 't1': 2.9, 'how': how}):
            s = slow_reads(base())
            s['blocking']['moves'] = [mv]
            code, out = self.run_fb(s, '--check')
            self.assertIn('K-GUARD exchanges[1]', out, mv)
        code, out = self.run_fb(slow_reads(base()), '--check')
        self.assertNotIn('K-GUARD exchanges[%d]' % CRASH, out)
        self.assertNotIn('K-GUARD exchanges[%d]' % LISTEN, out)

    # ---------------------------------------------------------------- 5. close_word

    # FIRES: the built spec says "close_word": "texie"; QUIET: the cards' own value passes through; a wrong value stops
    def test_close_word(self):
        b, _ = self.built(base())
        self.assertEqual(b.get('close_word'), 'texie')
        for v in ('jinjing', 'texie'):
            s = base()
            s['close_word'] = v
            b, _ = self.built(s)
            self.assertEqual(b.get('close_word'), v)
        s = base()
        s['close_word'] = '近景'
        code, out = self.run_fb(s, '--check')
        self.assertEqual(code, 2, out)
        self.assertIn('close_word', out)
        code, out = self.run_fb(base(), '--beats')
        self.assertEqual(code, 0, out)
        self.assertNotIn('close_word', out)       # the beats only: the spec's own top level keeps or sets it



class ReviewFixes(unittest.TestCase):
    """the independent review of 1.6.2 (22.11): head words, the faller of a hit on the place, close_word, the examples."""
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, SCRIPTS)
        import fight_build
        cls.F = fight_build

    def test_head_words(self):
        yes = ['the jaw and shoulder', 'his head and shoulders', '肩膀和下巴', '头的一侧', '他的头的侧面', 'just below the eye',
               'a jab to the chin', 'the helmet']
        no = ['腰眼', 'eye-level ribs', 'the chin strap', 'his guard at head height', 'the kidney']
        for t in yes:
            self.assertTrue(self.F.head_text(t), t)
        for t in no:
            self.assertFalse(self.F.head_text(t), t)

    def test_faller(self):
        F = self.F
        for t, who in (("@dana's round kick drops @rui and his shoulder thuds against the pallets", '@rui'),
                       ("@dana sweeps his legs and @rui's shoulder thuds against the pallets", '@rui'),
                       ('@mei drives @tomas two steps back into the van', '@tomas'),
                       ('@hamid falls backwards over the rim into the vat', '@hamid')):
            m = F.DRIVE_OBJ.search(t)
            f = F.FALLER.search(t)
            self.assertEqual((m.group(1) if m else None) or (f.group(1) if f else None), who, t)

    def test_close_word_case(self):
        tmp = tempfile.mkdtemp(prefix='fight_162b_')
        try:
            for v, ok in (('TEXIE', 0), ('Jinjing', 0), (None, 0), ('closeup', 2)):
                s = base()
                s['close_word'] = v
                p = os.path.join(tmp, 'c.json')
                with open(p, 'w', encoding='utf-8') as f:
                    json.dump(s, f, ensure_ascii=False)
                r = subprocess.run([sys.executable, '-I', os.path.join(SCRIPTS, 'fight_build.py'), p, '--check'],
                                   capture_output=True, text=True)
                self.assertEqual(r.returncode, ok, (v, r.stdout[-300:]))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_examples_open_on_time(self):
        for n in ('dock_fight', 'garage_trap', 'courtyard_staff'):
            r = subprocess.run([sys.executable, '-I', os.path.join(SCRIPTS, 'fight_build.py'),
                                os.path.join(EX, n + '.cards.json'), '--check'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout[-300:])
            self.assertNotIn('K-GUARD', r.stdout, n)
            self.assertNotIn('K-AFTERFACE', r.stdout, n)


if __name__ == '__main__':
    unittest.main(verbosity=2)
