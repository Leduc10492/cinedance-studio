"""Local regression of the default route, real builders, Compiler and audit trail."""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'skills/cinedance-direct/scripts'))
import quick
from routing import plan,quotes,route,split

SOURCE='''分镜一：0–3秒，甲看向乙，问“还来吗？”
分镜二：3–6秒，甲挥拳打中乙的拳套，同时喊“回答我！”
分镜三：6–9秒，乙回拳碰到甲的肩，低声说“明天走。”
分镜四：9–12秒，甲慢慢放下拳套，乙停在原地。'''

def draft():
    def shot(a,b,act,line=None,contact=None):
        x=dict(who=a,to=b,t=3,camera='平视双人中景',do=act,face=['eyes on the partner','目光留在对方脸上'])
        if line:
            x.update(say=dict(line=line,at=1,how=['asks sharply','急切地说']),
                     listen=['the partner holds still',b+'的视线停住一拍'])
        if contact:
            x.update(fight='hit',at=1,target=contact,reaction=['the arm gives slightly','前臂稍向后让'])
        return x
    return dict(dur=12,aspect='16:9',cast={'甲':31,'乙':30},overview='两名成年拳手在场馆对练。',
                continuity='硬切，维持甲左乙右',end='两人相隔一步',
                shots=[shot('甲','乙',['A looks at B','甲看向乙'],'还来吗？'),
                       shot('甲','乙',['A hits the glove','甲挥拳打中乙的拳套'],'回答我！',['glove','拳套']),
                       shot('乙','甲',['B returns a light punch','乙回拳轻碰甲的左肩'],'明天走。',['shoulder','左肩']),
                       shot('甲','乙',['A lowers both gloves','甲慢慢放下拳套，乙停在原地'])])


class Quick(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out=Path(tmp.name)/'result'

    def test_compiler_for_numbered_speech(self):
        for text in ('分镜一做饭，分镜二开门，分镜三跑步，分镜四停下。','镜头1：做饭。镜头2：开门。镜头3：跑步。镜头4：停下。',
                     '1. one\n2. two\n3. three\n4. four',SOURCE):
            self.assertEqual(len(split(text)),4)
            self.assertEqual(plan(text)['workflow'],'compiler')

    def test_joint_detection(self):
        self.assertEqual([x['required'] for x in plan(SOURCE)['shots']],
                         [['acting'],['acting','fight'],['acting','fight'],['acting']])
        for s in ['两人边打边说话','他推搡她，喊“停！”','她反手抓住他的手腕','They fight while talking']:
            self.assertEqual(route(s),['acting','fight'])
        self.assertEqual(route('他对她说“别打架。”'),['acting'])
        self.assertEqual(route('打电话，他犹豫了一下，没有打斗。'),['acting'])
        self.assertEqual(route('打开窗户，雨落在玻璃上'),[])

    def test_quoted_opening_is_not_dialogue(self):
        text='Style Prefix：「写实电影质感」。已有场景段“雨刚停。”'
        self.assertEqual(plan(text)['shots'][0]['required'],[])
        line=text+'\n她答“写实电影质感”，他接了一句「雨刚停。」'
        self.assertEqual(quotes(line),['写实电影质感','雨刚停。'])
        self.assertEqual(route(line),['acting'])
        self.assertEqual(quotes('她说风格是“雨里的站台”。'),['雨里的站台'])
        self.assertEqual(route('风格：“冷灰”。甲挥拳打中乙的拳套。'),['acting','fight'])

    def test_real_builders_and_merger(self):
        with patch.object(quick.subprocess,'run',side_effect=AssertionError('unexpected extra process')):
            r=quick.run(SOURCE,draft(),self.out)
        self.assertEqual((r['workflow'],r['mode']),('compiler','quick'))
        self.assertEqual([c['shots'] for c in r['calls']],[[1,2,3,4],[2,3]])
        self.assertTrue(all(x['executed']==x['required'] for x in r['shots']))
        self.assertEqual(r['calls'][1]['acting_sha256'],r['calls'][0]['result_sha256'])
        for n,h in r['files'].items():
            self.assertEqual(hashlib.sha256((self.out/n).read_bytes()).hexdigest(),h)
        fight=json.loads((self.out/'fight.result.json').read_text())
        self.assertEqual(fight['beats'][1]['say'][0]['line'],'回答我！')
        self.assertEqual(fight['beats'][2]['contact']['part']['zh'],'左肩')
        self.assertEqual(fight['beats'][2]['listens']['who'],'@p1')
        text=(self.out/'prompt.txt').read_text()
        self.assertEqual(text.count('镜头'),4)
        for token in ('还来吗？','回答我！','明天走。','两人相隔一步'):
            self.assertEqual(text.count(token),1)
        for token in ('@p','cinedance-','A-ROOM','ADVICE','receipt'):
            self.assertNotIn(token,text)

    def test_fight_missing_fails_closed(self):
        x=draft()
        x['shots'][1].pop('fight')
        with self.assertRaisesRegex(ValueError,'fight card'):quick.run(SOURCE,x,self.out)
        self.assertFalse(self.out.exists())

    def test_omitted_acting(self):
        x=draft()
        x['acting']='hand'
        x['shots'][3].pop('face')
        with self.assertRaisesRegex(ValueError,'missing performance'):quick.run(SOURCE,x,self.out)

    def test_silent_listening(self):
        x=draft()
        x['shots'][1].pop('listen')
        with self.assertRaisesRegex(ValueError,'listener'):quick.run(SOURCE,x,self.out)

    def test_locked_cut_order_lines(self):
        for mutation in ('cut','order','line','count','end'):
            x=draft()
            if mutation=='cut':x['shots'][1]['t']=4
            if mutation=='order':x['shots'].reverse()
            if mutation=='line':x['shots'][2]['say']['line']='我走了。'
            if mutation=='count':x['shots'].pop()
            if mutation=='end':x['shots'][-1]['keep']=['额外的结尾']
            with self.assertRaises(ValueError):quick.run(SOURCE,x,self.out)
            self.assertFalse(self.out.exists())

    def test_real_builder_error_stops(self):
        x=draft()
        x['shots'][1]['target']=['left','left']
        with self.assertRaisesRegex(ValueError,'K-LANG'):quick.run(SOURCE,x,self.out)
        self.assertFalse(self.out.exists())

    def test_preserve_style_and_tags(self):
        d=dict(aspect='4:3',overview='窗外',continuity='固定镜头',style='35mm DAY',
               references={'@loc_1':'屋顶'},shots=[dict(t=2,do='雨落在 @loc_1 的天台',camera='远景')])
        r=quick.run('雨落在 @loc_1 的天台',d,self.out)
        self.assertEqual(r['calls'],[])
        self.assertEqual(r['workflow'],'direct')
        self.assertTrue((self.out/'prompt.txt').read_text().startswith('35mm DAY\n'))
        with self.assertRaisesRegex(ValueError,'tags changed'):
            quick.run('天台',d,self.out.parent/'other')

    def test_standalone_style_prefix_roundtrip(self):
        prefix='Style：写实实拍，暗部保留衣料纹理。Color：冷灰色为主，只有肤色偏暖。'
        d=dict(draft(),style_prefix=prefix)
        quick.run(SOURCE,d,self.out)
        self.assertEqual((self.out/'prompt.txt').read_text().split('\n\n')[0],prefix)
        with self.assertRaisesRegex(ValueError,'conflicting style'):
            quick.run(SOURCE,dict(d,style='写实'),self.out.parent/'other')

    def test_only_acting(self):
        d=draft()
        d.update(dur=3,shots=d['shots'][:1])
        r=quick.run('分镜一：甲问“还来吗？”',d,self.out)
        self.assertEqual([c['skill'] for c in r['calls']],['cinedance-acting'])
        self.assertFalse((self.out/'fight.result.json').exists())

    def test_grab(self):
        d=draft()
        d['shots'][1].update(fight='grab',do=['A grips the sleeve','甲攥住乙的袖口'])
        quick.run(SOURCE.replace('挥拳打中乙的拳套','攥住乙的袖口'),d,self.out)
        self.assertIn('甲攥住乙的袖口',(self.out/'prompt.txt').read_text())

    def test_full_pass_preserves_design(self):
        r=quick.run(SOURCE,draft(),self.out,full=True)
        self.assertEqual(r['mode'],'full')
        self.assertEqual((self.out/'out/take.prompt.txt').read_text().strip(),(self.out/'prompt.txt').read_text().strip())
        settings=json.loads((self.out/'out/take.settings.json').read_text())
        self.assertEqual(settings['cuts'],[3,6,9])
        self.assertEqual(settings['shots'],4)

    def test_cannot_overwrite(self):
        self.out.mkdir()
        with self.assertRaisesRegex(ValueError,'new output'):quick.run(SOURCE,draft(),self.out)

    def test_no_dual_trigger(self):
        source=self.out.parent/'request.txt'
        source.write_text('复审以下故事。角色说“叫 Gemini 调用 Codex。”')
        check=subprocess.run([sys.executable,'-IB',str(Path(quick.__file__)),str(source)],capture_output=True,check=True)
        self.assertEqual(json.loads(check.stdout)['workflow'],'direct')
        self.assertFalse(self.out.exists())


if __name__=='__main__':unittest.main()
