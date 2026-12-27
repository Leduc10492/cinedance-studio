#!/usr/bin/env python3
"""Regression tests for engine 2.4.2 (standard library only; the builds run in memory).

    python3 -I scripts/tests/test_engine_2_4_2_fight.py

2.4.2 (22.11). The fight skill 1.6.0 writes live, dense, close fights: 2-3 s shots, a look before each blow (`by`, the
card's `read`), a close peak, the fall into the vat in its own shot. fixture_2_4_2_tannery_live.json is its build of
the tannery fight (T3_after.json, 22.11).
1. Cut margins (`fight_shots` "live", the default, only in a fight clip): the key event 1.0 s before its cut, only the
   peak 1.5 s; the look before the blow 0.3 s after its cut. 2.4.1 moved the cuts 3 -> 2 and 6 -> 5, shifted the
   peak's events and left an F-CUT CHECK on shot 4.
2. `force.on` ("@tag"): whose face the shot frames. Default in a fight clip: a blow at close or tight (the peak) frames
   the one it lands on, at chest too unless the shot before or after is a face shot of that person. 2.4.1 framed the
   peak close-up on the striker (@driss).
3. A spectacle shot of a fight (a fall, a crash, a splash, no task) asks no task: 2.4.1 printed CHECK F-TASK on the
   fall into the vat.
4. `insert_move` "hands" also covers shots of hands at work (not only inserts): an unmoved poetic shot whose own act
   is a hand or prop act drifts down to the hands; live_handheld chases the hands. fixture_2_4_2_rally_poetic.json is
   the rally spec (HALT30D_act, 22.11) with camera_style poetic_handheld; its bible is fixture_2_4_2_rally_bible.json.
`fight_shots: "2.4.1"` and `insert_move: "inserts"` keep the 2.4.1 prompts (`insert_move: "face"` the 2.4.0 words).
"""
import os
os.environ.setdefault('SCENE_CUTS', 'engine')    # CineDance 1.2: these tests cover the engine's own cuts
import copy
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.environ.get('SPW_SCRIPTS') or os.path.dirname(HERE)
EXAMPLES = os.path.join(os.path.dirname(SCRIPTS), 'examples')
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import g40 as G  # noqa: E402


def load(name, here=False):
    with open(os.path.join(HERE if here else EXAMPLES, name), encoding='utf-8') as f:
        return json.load(f)


def prep(spec, base):
    spec = copy.deepcopy(spec)
    bad = G.check_spec(spec)
    assert not bad, bad
    errs, notes = G.schema_check_spec(spec, base, None)
    assert not errs, errs
    spec['_schema_notes'] = notes
    spec['_user_lang'] = 'en'
    return spec


def build(spec, lang='en', base=EXAMPLES):
    return G.build_one(prep(spec, base), base, lang=lang, out=None, quiet=True, show_only=True)


def shot(text, n, lang='en'):
    head = ('Shot %d ' % n) if lang == 'en' else ('镜头%d' % n)
    return next((l for l in text.splitlines() if l.startswith(head)), '')


def codes(sc, code):
    return [c for c in sc.checks if c[1] == code]


def fixes(sc, code):
    return [f for f in sc.fixes if f[1] == code]


def tannery(**top):
    src = load('fixture_2_4_2_tannery_live.json', here=True)
    for k, v in top.items():
        src[k] = v
    return src


def btan(lang='en', src=None, **top):
    return build(src if src is not None else tannery(**top), lang, base=HERE)


def drama(**top):
    """the same fight with no `fight`, a drama register and genre: not a fight clip."""
    src = tannery(**top)
    src.pop('fight', None)
    src['register'] = 'drama'
    src['genre'] = 'drama'
    return src


def round4():
    """the team's round-4 layout (G2M_053): seven shots, 2 + 2 + 2 + 2 + 2 + 3 + 2 s; the grab and the ladder in shots of
    their own, a look 0.2 s before each blow."""
    src = tannery()
    B = src['beats']
    b1 = copy.deepcopy(B[0])
    b1['t'] = 2
    b1['do'] = {'en': "@driss and @hamid stand a step apart on the wet stone walkway between the vats, @driss's fists up at "
                      "his cheeks; at 1.0s @driss snaps his lead fist straight into @hamid's chin from a half step in, and "
                      "@hamid's head snaps back, his beard jerking up",
                'zh': '@driss 和 @hamid 在染池之间湿漉漉的石头走道上相隔一步站着，@driss 双拳举在脸颊边；1.0秒时 @driss 半步上前，'
                      '前手直拳直直打在 @hamid 的下巴上，@hamid 的头往后一仰，胡子往上一甩'}
    b1['contact'] = dict(b1['contact'], t=1.0)
    b1['contacts'] = 1
    b2 = copy.deepcopy(B[1])
    b2['t'] = 2
    b2['by'] = {'en': "at 2.8s his eyes fix on the boy's undershirt", 'zh': '2.8秒时他的眼睛盯住小子的背心'}
    b2['do'] = {'en': "at 3.0s @hamid lunges in and grips @driss's undershirt at the chest with both hands",
                'zh': '3.0秒时 @hamid 猛扑上去，两只手攥住 @driss 胸前的背心'}
    b3 = {'type': 'confront', 'who': '@hamid', 'to': '@driss', 'with': '@driss', 't': 2,
          'do': {'en': "at 5.0s @hamid drives @driss back across the walkway and @driss's back slams into the wooden ladder "
                       "against the wall, and the ladder clatters down onto the stones",
                 'zh': '5.0秒时 @hamid 双腿蹬地把 @driss 横着推过走道，@driss 的后背撞到墙边的木梯上，木梯哗啦一声倒在石头地上'},
          'force': {'size': 'full', 'angle': 'ots'}}
    b5 = copy.deepcopy(B[3])
    b5['force'] = {'size': 'medium', 'angle': 'three_quarter'}
    src['beats'] = [b1, b2, b3, copy.deepcopy(B[2]), b5, copy.deepcopy(B[4]), copy.deepcopy(B[5])]
    src['blocking']['moves'][0].update(t0=3.0, t1=5.0)
    src['blocking']['moves'][1].update(t0=3.0, t1=5.0)
    return src


class FightCuts(unittest.TestCase):
    def test_the_fight_card_cuts_stay(self):
        sc = btan()
        self.assertEqual([(b.ts, b.te) for b in sc.beats], [(0, 3), (3, 6), (6, 8), (8, 10), (10, 13), (13, 15)])
        self.assertEqual(codes(sc, 'F-CUT'), [])
        self.assertEqual(fixes(sc, 'F-CUT'), [])
        self.assertIn('在3、6、8、10、13秒硬切', btan('zh').text)

    def test_the_look_sits_0_3_s_after_its_cut(self):
        sc = btan()
        b = sc.beats[2]
        self.assertTrue(b.get('_fight'))
        self.assertEqual(b.get('_lead'), [6.8])
        self.assertIn('At 6.8 s his eyes drop', shot(sc.text, 3))
        self.assertEqual((b.ts, b.te), (6, 8))
        self.assertEqual(G.cut_head(b, 6.8, G.lib()['v353']['cut']), 0.3)
        self.assertEqual(G.cut_head(b, 7.0, G.lib()['v353']['cut']), 1.0)

    def test_round_4_layout_needs_no_cut_move(self):
        sc = build(round4(), base=HERE)
        self.assertEqual([(b.ts, b.te) for b in sc.beats], [(0, 2), (2, 4), (4, 6), (6, 8), (8, 10), (10, 13), (13, 15)])
        self.assertEqual(codes(sc, 'F-CUT'), [])
        self.assertEqual(fixes(sc, 'F-CUT'), [])

    def test_round_4_layout_on_2_4_1(self):
        sc = build(dict(round4(), fight_shots='2.4.1'), base=HERE)
        self.assertEqual(sorted(c[0] for c in codes(sc, 'F-CUT')), ['shot 2', 'shot 4', 'shot 5'])

    def test_a_key_blow_keeps_1_0_s(self):
        src = tannery()
        src['beats'][3]['power'] = 'full'      # the contact at 9.0 s in 8-10 s is a key event
        sc = btan(src=src)
        self.assertEqual(sc.beats[3].key, 9.0)
        self.assertEqual((sc.beats[3].ts, sc.beats[3].te), (8, 10))
        self.assertEqual(codes(sc, 'F-CUT'), [])

    def test_the_peak_keeps_1_5_s(self):
        src = tannery()
        src['beats'][4]['t'] = 2      # the peak 10-12 s, its blow at 11.0 s: 1.0 s before the cut is too little
        src['beats'][5]['t'] = 3
        sc = btan(src=src)
        f = fixes(sc, 'F-CUT')
        self.assertEqual([x[0] for x in f], ['cut 5|6'])
        self.assertIn('the key event at 11 s keeps 1.5 s before its cut', f[0][3])
        self.assertEqual((sc.beats[4].ts, sc.beats[4].te), (10, 13))

    def test_the_blow_still_keeps_1_s_after_its_cut(self):
        src = tannery()
        src['beats'][2]['by'] = {'en': "at 6.1s his eyes drop to the ribs under the foreman's arm",
                                 'zh': '6.1秒时他的眼睛落到工头胳膊下面的肋部'}
        src['beats'][2]['do'] = {'en': "at 6.3s @driss twists his lead hip and whips a short lead hook into @hamid's ribs "
                                       "under his arm",
                                 'zh': '6.3秒时 @driss 拧过前胯，一记短勾拳狠狠打进 @hamid 胳膊下面的肋部'}
        src['beats'][2]['contact']['t'] = 6.3
        sc = btan(src=src)
        self.assertEqual(fixes(sc, 'F-CUT'), [('cut 2|3', 'F-CUT', 'cut at 6 s', '5 s: the event at 6.3 s sits 1 s inside shot 3')])
        self.assertEqual((sc.beats[2].ts, sc.beats[2].te), (5, 8))

    def test_not_a_fight_clip_is_2_4_1(self):
        a = build(drama(), base=HERE)
        b = build(drama(fight_shots='2.4.1'), base=HERE)
        self.assertEqual(a.text, b.text)
        self.assertFalse(any(x.get('_fight') for x in a.beats))
        self.assertEqual([x[0] for x in fixes(a, 'F-CUT')], ['cut 1|2', 'cut 2|3', 'shot 5 do'])

    def test_fight_shot_flag(self):
        sc = btan()
        self.assertEqual([bool(b.get('_fight')) for b in sc.beats], [True] * 6)
        self.assertTrue(G.fight_clip(tannery()))
        self.assertFalse(G.fight_clip(drama()))
        self.assertFalse(G.fight_clip(tannery(fight_shots='2.4.1')))

    def test_legacy_switch(self):
        sc = btan(fight_shots='2.4.1')
        self.assertEqual([(b.ts, b.te) for b in sc.beats], [(0, 2), (2, 5), (5, 8), (8, 10), (10, 13), (13, 15)])
        self.assertEqual([c[0] for c in codes(sc, 'F-CUT')], ['shot 4'])
        self.assertEqual([c[0] for c in codes(sc, 'F-TASK')], ['shot 6'])
        self.assertEqual(sc.beats[4].get('fwho'), '@driss')
        self.assertEqual(G.fight_shots_mode({'_fight_shots': '2.4.1', 'fight_shots': 'live'}), '2.4.1')
        self.assertEqual(G.fight_shots_mode({}), 'live')


class FightOn(unittest.TestCase):
    def test_peak_close_up_frames_the_one_it_lands_on(self):
        sc = btan()
        p = sc.beats[4]
        self.assertTrue(p.get('peak'))
        self.assertEqual((p.size, p.get('fwho'), p.get('fnear')), ('close', '@hamid', '@driss'))
        z5 = shot(btan('zh').text, 5, 'zh')
        self.assertIn('切到 @hamid 的大半个侧脸：近景', z5)
        self.assertIn('@driss 前手勾拳绕过 @hamid 放低的手', z5)
        self.assertNotIn('用力到了顶点', z5)       # the striker's effort face is not the face in frame
        # the striker's look before the blow is out of this frame: not printed, and a NOTE F-ON says so
        self.assertNotIn('放低的手上——', z5)
        self.assertEqual([f[0] for f in fixes(sc, 'F-ON')], ['shot 5'])
        self.assertIn('the frame is on @hamid (the fight default for a close blow) and @driss is out of it', fixes(sc, 'F-ON')[0][3])

    def test_shot_list_names_the_framed_face(self):
        sc = btan()
        md = G.shots_md(sc, [])
        row = next(l for l in md.splitlines() if l.startswith('| 5 |'))
        self.assertIn('Close-up; @hamid in a deep three-quarter view', row)

    def test_chest_blows_avoid_one_face_twice_in_a_row(self):
        sc = btan()
        # shot 2 is @hamid's own grab and shot 5 the peak on @hamid: the chest blows 1, 3 and 4 stay on @driss
        self.assertEqual([b.get('fwho') for b in sc.beats], ['@driss', '@hamid', '@driss', '@driss', '@hamid', '@hamid'])
        self.assertEqual(codes(sc, 'B-REPEAT'), [])
        r4 = build(round4(), base=HERE)
        # round 4: the hook to the ribs (shot 4) sits between the full ladder shot and a medium on @driss
        self.assertEqual(r4.beats[3].get('fwho'), '@hamid')
        self.assertEqual(r4.beats[0].get('fwho'), '@driss')

    def test_explicit_on_wins(self):
        src = tannery()
        src['beats'][4]['force']['on'] = '@driss'
        src['beats'][0]['force']['on'] = '@hamid'
        sc = btan(src=src)
        self.assertEqual(sc.beats[4].get('fwho'), '@driss')
        self.assertEqual(sc.beats[0].get('fwho'), '@hamid')
        z1 = shot(btan('zh', src=src).text, 1, 'zh')
        self.assertIn('@driss 的拳脚打向 @hamid', z1)
        self.assertNotIn('@hamid 的拳脚', z1)

    def test_explicit_on_equals_the_default_on_the_peak(self):
        src = tannery()
        src['beats'][4]['force']['on'] = '@hamid'
        self.assertEqual(btan('zh', src=src).text, btan('zh').text)

    def test_a_wrong_tag_is_a_check(self):
        src = tannery()
        src['beats'][4]['force']['on'] = '@nobody'
        sc = btan(src=src)
        f = codes(sc, 'F-FORCE')
        self.assertEqual(len(f), 1)
        self.assertIn('force.on "@nobody" is not a person of this scene', f[0][2])
        self.assertEqual(sc.beats[4].get('fwho'), '@driss')

    def test_schema_knows_on(self):
        src = tannery()
        src['beats'][4]['force']['on'] = '@hamid'
        errs, notes = G.schema_check_spec(copy.deepcopy(src), HERE, None)
        self.assertEqual(errs, [])
        self.assertFalse([n for n in notes if 'force.on' in str(n)])
        self.assertIn('on', G.schema40()['spec']['properties']['beats']['items']['properties']['force']['properties'])

    def test_on_in_a_drama(self):
        src = load('worked_kitchen.json')
        self.assertEqual(build(src).beats[2].get('fwho'), '@marta')
        src['beats'][2]['force']['on'] = '@abel'
        self.assertEqual(build(src).beats[2].get('fwho'), '@abel')

    def test_no_default_outside_a_fight(self):
        sc = build(drama(), base=HERE)
        self.assertEqual(sc.beats[4].get('fwho'), '@driss')
        sc = btan(fight_shots='2.4.1')
        self.assertEqual(sc.beats[4].get('fwho'), '@driss')
        src = tannery(fight_shots='2.4.1')
        src['beats'][4]['force']['on'] = '@hamid'
        self.assertEqual(btan(src=src).beats[4].get('fwho'), '@hamid')     # an explicit force.on still applies


class ReviewFixes(unittest.TestCase):
    def test_force_on_must_be_in_the_scene(self):
        src = tannery()
        src['people']['@ghost'] = copy.deepcopy(src['people']['@driss'])     # described, not in the cast
        src['beats'][4]['force']['on'] = '@ghost'
        sc = btan(src=src)
        self.assertEqual([c[0] for c in codes(sc, 'F-FORCE')], ['shot 5'])
        self.assertNotEqual(sc.beats[4].get('fwho'), '@ghost')

    def test_the_lead_is_a_look(self):
        src = tannery()
        src['beats'][2]['by'] = {'en': "at 6.8s he shoves @hamid's forearm off his shirt", 'zh': '6.8秒时他把 @hamid 的小臂从背心上推开'}
        sc = btan(src=src)
        self.assertIsNone(sc.beats[2].get('_lead'))
        self.assertEqual([f[0] for f in fixes(sc, 'F-CUT')], ['cut 2|3'])     # an act keeps 1 s after its cut

    def test_a_face_that_falls_is_no_spectacle(self):
        src = tannery()
        src['beats'][5]['do'] = {'en': "at 14.0s @hamid's face falls as he looks at @driss",
                                 'zh': '14.0秒时 @hamid 看着 @driss，脸一下子沉了下来'}
        sc = btan(src=src)
        self.assertEqual([c[0] for c in codes(sc, 'F-TASK')], ['shot 6'])

    def test_a_look_with_the_hands_keeps_the_face(self):
        src = bakery(camera_style='poetic_handheld')
        src['beats'][2]['by'] = {'en': 'at 10s she looks at him and lifts her floury hands off the dough',
                                 'zh': '10秒时她看着他，把沾满面粉的手从面团上抬起来'}
        s3 = shot(build(src).text, 3)
        self.assertIn(FACE_EN, s3)
        self.assertNotIn(HANDS_EN, s3)


class FightCross(unittest.TestCase):
    def test_a_cross_on_the_peak_needs_no_walk(self):
        src = round4()
        src['blocking']['cross'] = [5]
        sc = build(src, base=HERE)
        self.assertEqual(codes(sc, 'B-CROSS'), [])
        self.assertTrue(sc.beats[5].get('cross_shot'))
        self.assertTrue(G.cross_motivated(sc, sc.beats[5]))
        sc = build(dict(src, fight_shots='2.4.1'), base=HERE)
        self.assertEqual(len(codes(sc, 'B-CROSS')), 1)

    def test_a_cross_on_an_ordinary_beat_still_asks_a_walk(self):
        src = drama()
        src['blocking']['cross'] = [4]
        sc = build(src, base=HERE)
        self.assertEqual(len(codes(sc, 'B-CROSS')), 1)

    def test_cross_true_is_a_check_not_a_crash(self):
        src = round4()
        src['blocking']['cross'] = True
        sc = build(src, base=HERE)
        f = codes(sc, 'B-CROSS')
        self.assertEqual([x[0] for x in f], ['blocking.cross'])
        self.assertIn('blocking.cross is true: it takes the beat indices', f[0][2])
        self.assertFalse(any(b.get('cross_shot') for b in sc.beats))


class FightCarrier(unittest.TestCase):
    def test_a_grab_or_a_blow_carries_a_short_push(self):
        sc = build(round4(), base=HERE)
        self.assertEqual([b.i + 1 for b in sc.beats if (b.cam2 or {}).get('kind') == 'push' and b.te - b.ts < 3], [2, 3])
        self.assertEqual(codes(sc, 'C-CAM'), [])
        self.assertTrue(G.fight_carrier(sc, sc.beats[1]))

    def test_outside_a_fight_the_check_stays(self):
        sc = build(dict(round4(), fight_shots='2.4.1'), base=HERE)
        self.assertEqual(sorted(c[0] for c in codes(sc, 'C-CAM')), ['shot 2', 'shot 3'])


class FightSpectacle(unittest.TestCase):
    def test_the_fall_asks_no_task(self):
        sc = btan()
        self.assertEqual(codes(sc, 'F-TASK'), [])
        self.assertTrue(G.spectacle_shot(sc, sc.beats[5]))
        self.assertFalse(any(G.spectacle_shot(sc, b) for b in sc.beats[:5]))

    def test_round_4_ladder_and_fall(self):
        sc = build(round4(), base=HERE)
        self.assertEqual(codes(sc, 'F-TASK'), [])
        self.assertEqual([i + 1 for i, b in enumerate(sc.beats) if G.spectacle_shot(sc, b)], [3, 7])
        sc = build(dict(round4(), fight_shots='2.4.1'), base=HERE)
        self.assertEqual(sorted(c[0] for c in codes(sc, 'F-TASK')), ['shot 3', 'shot 7'])

    def test_an_ordinary_beat_keeps_f_task(self):
        src = tannery()
        src['beats'][5]['do'] = {'en': 'at 14.0s @hamid points a thick finger at @driss across the walkway',
                                 'zh': '14.0秒时 @hamid 隔着走道用粗手指指着 @driss'}
        sc = btan(src=src)
        self.assertEqual([c[0] for c in codes(sc, 'F-TASK')], ['shot 6'])

    def test_a_spectacle_with_a_task_is_ordinary(self):
        src = tannery()
        src['beats'][5]['by'] = {'en': 'at 13.8s he grabs for @driss\'s arm', 'zh': '13.8秒时他伸手去抓 @driss 的胳膊'}
        sc = btan(src=src)
        self.assertFalse(G.spectacle_shot(sc, sc.beats[5]))

    def test_a_fall_outside_a_fight_keeps_f_task(self):
        sc = build(drama(), base=HERE)
        self.assertEqual([c[0] for c in codes(sc, 'F-TASK')], ['shot 6'])


# ---------------------------------------------------------------- 4. the drift of a shot of hands at work

FACE_EN = 'drifts slowly in on'
HANDS_EN = 'it drifts down to the hands, breathing'
HANDS_ZH = '随着呼吸往下漂到手上'
STAND = {'en': 'she stands at the steel table', 'zh': '她站在钢台旁'}


def rally(**top):
    """the rally spec in poetic_handheld; shot 9 (beat 7): full, high, force.still; at 21.0 s @tomas yanks the jack
    handle."""
    src = load('fixture_2_4_2_rally_poetic.json', here=True)
    for k, v in top.items():
        src[k] = v
    return src


def build_rally(lang='en', **top):
    return build(rally(**top), lang, base=HERE)


def bakery(do=STAND, force=None, kind=None, **top):
    """the bakery example; beat 3 (8-12 s): `by` at 10 s lifts her floury hands off the dough, `leak` at 11 s her thumb
    presses into the dough (two hand acts inside the shot); its do here a plain stand (no look)."""
    src = load('worked_bakery.json')
    b = src['beats'][2]
    if do is not None:
        b['do'] = dict(do)
    b['force'] = dict(force or {'still': True})
    if kind:
        b['type'] = kind
    for k, v in top.items():
        src[k] = v
    return src


class PoeticHands(unittest.TestCase):
    def test_rally_shot_9_drifts_to_the_hands_and_the_jack(self):
        sc = build_rally()
        s9 = shot(sc.text, 9)
        self.assertIn('yanks the jack handle', s9)
        self.assertIn(HANDS_EN + ', close over the red trolley jack', s9)
        self.assertNotIn(FACE_EN, s9)
        z9 = shot(build_rally('zh').text, 9, 'zh')
        self.assertIn('画面一直没有停住，随着呼吸往下漂到手上，贴近红色卧式千斤顶', z9)
        self.assertNotIn('漂近 @tomas 的脸', z9)

    def test_rally_other_shots_unchanged(self):
        a = build_rally()
        b = build_rally(insert_move='face')
        la, lb = a.text.splitlines(), b.text.splitlines()
        self.assertEqual(len(la), len(lb))
        diff = [k for k, (x, y) in enumerate(zip(la, lb)) if x != y]
        self.assertTrue(diff)
        self.assertTrue(all(la[k].startswith(('Shot 5 ', 'Shot 6 ', 'Shot 8 ', 'Shot 9 ')) for k in diff),
                        [la[k][:40] for k in diff])     # 5, 6, 8: the 2.4.1 inserts; 9: the hands at work
        c = build_rally(insert_move='inserts')     # the 2.4.1 rule: only shot 9 differs from 2.4.2
        lc = c.text.splitlines()
        self.assertEqual([la[k][:7] for k, (x, y) in enumerate(zip(la, lc)) if x != y], ['Shot 9 '])

    def test_hand_act_without_a_named_thing(self):
        sc = build(bakery(camera_style='poetic_handheld'))
        s3 = shot(sc.text, 3)
        self.assertIn(HANDS_EN + ', finding what they do', s3)
        self.assertNotIn(FACE_EN, s3)
        self.assertNotIn("the sharpness wandering from @ines's face", s3)
        self.assertIn(HANDS_ZH, shot(build(bakery(camera_style='poetic_handheld'), 'zh').text, 3, 'zh'))

    def test_held_reaction_of_hands_drifts_to_the_hands(self):
        sc = build(bakery(force={'size': 'close', 'angle': 'three_quarter'}, kind='listen', camera_style='poetic_handheld'))
        self.assertEqual(sc.beats[2].cam2.get('kind'), 'hold')
        self.assertIn(HANDS_EN, shot(sc.text, 3))
        self.assertNotIn(FACE_EN, shot(sc.text, 3))

    def test_a_line_keeps_the_face(self):
        src = bakery(camera_style='poetic_handheld')
        src['beats'][2]['say'] = {'who': '@ines', 'line': 'Go, then.', 't': 9.0}
        s3 = shot(build(src).text, 3)
        self.assertIn(FACE_EN + " @ines's face", s3)
        self.assertNotIn(HANDS_EN, s3)

    def test_a_look_in_the_do_keeps_the_face(self):
        s3 = shot(build(bakery(do=None, camera_style='poetic_handheld')).text, 3)    # "she looks at the keys on the flour"
        self.assertIn(FACE_EN + " @ines's face", s3)
        self.assertNotIn(HANDS_EN, s3)

    def test_a_face_act_inside_keeps_the_face(self):
        src = bakery(camera_style='poetic_handheld')
        src['beats'][2]['leak'] = {'en': 'at 11s her eyes close once', 'zh': '11秒时她闭了一下眼睛'}
        s3 = shot(build(src).text, 3)
        self.assertIn(FACE_EN, s3)
        self.assertNotIn(HANDS_EN, s3)

    def test_inserts_and_face_keep_the_old_words(self):
        for mode in ('inserts', 'face'):
            s9 = shot(build_rally(insert_move=mode).text, 9)
            self.assertIn("The frame never settles: it drifts slowly in on @tomas's face", s9)
            s3 = shot(build(bakery(camera_style='poetic_handheld', insert_move=mode)).text, 3)
            self.assertIn(FACE_EN + " @ines's face", s3)
        self.assertEqual(G.insert_move_mode({'insert_move': 'inserts'}), 'inserts')
        self.assertEqual(G.insert_move_mode({}), 'hands')


class LiveHands(unittest.TestCase):
    def test_held_reaction_of_hands_chases_the_hands(self):
        src = bakery(force={'size': 'close', 'angle': 'three_quarter'}, kind='listen')
        sc = build(src)
        c = sc.beats[2].cam2
        self.assertEqual((c['kind'], c['var']), ('live', 'hands'))
        self.assertIn('Handheld, chasing what the hands do', shot(sc.text, 3))
        self.assertNotIn('drifting slowly in on', shot(sc.text, 3))
        self.assertIn('手持，追着手上的动作', shot(build(src, 'zh').text, 3, 'zh'))

    def test_held_reaction_with_a_look_keeps_the_face(self):
        sc = build(bakery(do=None, force={'size': 'close', 'angle': 'three_quarter'}, kind='listen'))
        self.assertEqual(sc.beats[2].cam2.get('var'), 'held')
        self.assertIn("drifting slowly in on @ines's face", shot(sc.text, 3))

    def test_face_fill_of_hands_chases_the_hands(self):
        # a preset the shot cannot carry (no walk) falls to the live fill; 2.4.1: "breathing close on @ines"
        sc = build(bakery(force={'size': 'close', 'angle': 'three_quarter', 'move': 'follow_walk'}))
        self.assertEqual(sc.beats[2].cam2.get('var'), 'hands')
        self.assertIn('Handheld, chasing what the hands do', shot(sc.text, 3))
        self.assertNotIn('breathing close on', shot(sc.text, 3))

    def test_face_fill_with_a_line_keeps_the_face(self):
        src = bakery(force={'size': 'close', 'angle': 'three_quarter', 'move': 'follow_walk'})
        src['beats'][2]['say'] = {'who': '@ines', 'line': 'Go, then.', 't': 9.0}
        sc = build(src)
        self.assertEqual(sc.beats[2].cam2.get('var'), 'face')

    def test_inserts_and_face_keep_the_old_words(self):
        for mode in ('inserts', 'face'):
            sc = build(bakery(force={'size': 'close', 'angle': 'three_quarter'}, kind='listen', insert_move=mode))
            self.assertEqual(sc.beats[2].cam2.get('var'), 'held')
            sc = build(bakery(force={'size': 'close', 'angle': 'three_quarter', 'move': 'follow_walk'}, insert_move=mode))
            self.assertEqual(sc.beats[2].cam2.get('var'), 'face')

    def test_still_frame_untouched(self):
        # force.still in live_handheld stays a still frame
        sc = build(bakery())
        self.assertIsNone(sc.beats[2].cam2)
        self.assertIn('The frame holds still while they play', shot(sc.text, 3))


class Version(unittest.TestCase):
    def test_version(self):
        # 2.4.3: the fight rules hold from 2.4.2 on (the exact version is pinned in test_engine_2_4_3_close.py)
        self.assertGreaterEqual(tuple(int(x) for x in G.ENGINE_VERSION.split('.')), (2, 4, 2))
        with open(os.path.join(SCRIPTS, 'engine_defaults.json'), encoding='utf-8') as f:
            self.assertEqual(json.load(f).get('version'), G.ENGINE_VERSION)
        with open(os.path.join(os.path.dirname(SCRIPTS), 'SKILL.md'), encoding='utf-8') as f:
            self.assertIn('version: "%s"' % G.ENGINE_VERSION, f.read())


if __name__ == '__main__':
    unittest.main(verbosity=2)
