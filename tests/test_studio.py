"""Offline coverage of Studio shot draft replay."""
import json, tempfile, os, hashlib, unittest, subprocess, sys
from pathlib import Path
from copy import deepcopy
TESTS = Path(__file__).resolve().parent
sys.path[:0] = [str(TESTS), str(TESTS.parent / 'skills/cinedance-direct/scripts')]
import quick
import test_quick as compat

def art():
    return dict(style_prefix='Style：平涂动画，边线细而有棱角。Lighting：亮面分两阶，逆光只剩窄白边。Color：蓝灰占大面，暖红留给移动物。Surface realism：布料吸光，金属反光只画一根硬线。',
        overview=dict(setting='海堤迎风的一侧正下小雨',intent='风把旗面掀向岸的一边',mood='远处逐渐隐去',look='饱和的红从灰墙上分离',key_image='旗角贴着杆顶'),
        location=dict(place='海堤立在远景右侧',light='右上来的天光擦过杆身，背浪处压暗'),
        aspect='4:3',silent=True,mix='全程静音',end_at=2.2,end='旗角留在杆顶',continuity='保持风向和明暗侧',
        shots=[dict(t=3,insert=True,camera='固定全景',position='前景左下是岸沿',focus='远处轮廓清楚',do='一阵风把旗面扬起',
                    events=[dict(at=1,until=2.2,text='旗角卷到杆顶')],cut='停稳以后切出')])

def actor(name):
    return dict(look=name+'的短衣齐腰，领口有折痕',play=name+'等对方把手抬起才卸力',want=['make room','逼对方留出一条路'],
                against=['a closed guard','对手合拢的护具'],eyes=['watch the shoulder','视线守在对方肩上'],tactic=['test the gap','用试探动作寻找空隙'],voice=['dry voice','音色干而短'])
def duel():
    d=compat.draft()
    d.update(people={a:actor(a) for a in d['cast']},speech='Mandarin',style_prefix=art()['style_prefix'],
             overview=dict(setting='白灯落在训练垫边缘',intent='甲试探乙会不会留下',direction='甲用出手逼回应，乙把力收回',stakes='乙若退出，甲得独自训练',subtext='约定的时间透露了告别在即',mood='呼吸盖过空场的回声',look='深色手套和浅垫分开',peak='回拳变轻',key_image='两人隔一步'),
             bed='空厅回声',mix='说话略高于脚步',end_at=2.5,
             location=dict(place='训练垫横向展开',light='顶灯照亮训练垫正中'),props={'拳套':{'look':'暗红面皮','states':'双方始终戴着'}})
    for i,s in enumerate(d['shots']):
        s.update(position='甲左乙右',focus='焦点在两只手之间',cut='循动作切',frame='medium, profile',face_at=.6,peak=i==2)
        if s.get('say'):
            s['say'].update(until=1.8,group=1 if i!=2 else 2)
            s['listen_at']=2
    return d

class Studio(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dest=Path(self.tmp.name)/'out'
    def build(self,d,source='海堤上，风吹起旗面。',**kw):
        result=quick.run(source,d,self.dest,legacy=False,**kw)
        self.assertEqual(result['draft_format'],'studio')
        for file,digest in result['files'].items():self.assertEqual(hashlib.sha256((self.dest/file).read_bytes()).hexdigest(),digest)
        self.assertTrue(all(r['required']==r['executed'] for r in result['shots']))
        self.assertEqual(json.loads((self.dest/'shots.json').read_bytes()),d)
        return result,(self.dest/'prompt.txt').read_text()
    def test_silent_animation_without_actors(self):
        r,p=self.build(art())
        self.assertEqual(r['calls'],[])
        self.assertTrue(p.startswith(art()['style_prefix']+'\n\n场景　海堤'))
        self.assertNotIn('对白',p)
        self.assertEqual(r['timing']['hold'],.8)
        self.assertIn('1–2.2秒，旗角卷到杆顶',p)
    def test_primary_cli_fails_for_short_original(self):
        root=self.dest.parent
        (root/'in').write_text('海堤上，风吹起旗面。')
        (root/'d').write_text(json.dumps(dict(aspect='4:3',overview='海堤',continuity='不切镜',shots=[dict(t=3,camera='广角',do='风吹旗面')])))
        cmd=[sys.executable,'-IB',quick.__file__,str(root/'in'),str(root/'d'),'--out',str(self.dest)]
        self.assertNotEqual(subprocess.run(cmd,capture_output=True).returncode,0)
        self.assertFalse(self.dest.exists())
        self.assertEqual(subprocess.run(cmd+['--legacy'],capture_output=True).returncode,0)
    def test_legacy_cannot_swallow_studio(self):
        with self.assertRaisesRegex(ValueError,'legacy'):quick.run('远方',art(),self.dest,legacy=True)
    def test_user_locked_short(self):
        d=art()
        d['style_prefix']={'verbatim':'黑白木刻','source':'request.txt'}
        d['overview']={'verbatim':'空堤一面旗。','source':'request.txt'}
        r,p=self.build(d,'风格：“黑白木刻”。场景段：“空堤一面旗。”')
        self.assertTrue(p.startswith('黑白木刻\n\n场景　空堤一面旗。\n'))
        self.assertEqual(r['opening']['style']['origin'],'verbatim')
    def test_omit_authorized(self):
        d=art()
        d['style_prefix']=d['overview']={'omit':'用户指定仅要执行段'}
        _,p=self.build(d,'仅要执行段，旗。')
        self.assertNotIn('Style',p)
        self.assertNotIn('场景　',p)
    def test_bad_opening(self):
        for patch in [dict(style_prefix=None),dict(style_prefix='Style：写实电影质感。'),dict(style_prefix='写实'),dict(style='另一个方向'),dict(overview='风吹旗。'),dict(overview={'setting':'海边'}),dict(style_prefix={'verbatim':'黑白','source':'request.txt'})]:
            with self.subTest(data=patch),self.assertRaises(ValueError):self.build(dict(art(),**patch))
            self.assertFalse(self.dest.exists())
    def test_joint_builders_faithful(self):
        d=duel()
        r,p=self.build(d,compat.SOURCE)
        self.assertEqual([c['shots'] for c in r['calls']],[[1,2,3,4],[2,3]])
        self.assertEqual(r['timing']['peak'],3)
        self.assertEqual(r['timing']['dialogue_groups'][0]['turns'],[2.2])
        self.assertIn('4–4.8秒　甲 对 乙',p)
        self.assertEqual(p.count('“回答我！”'),1)
        self.assertIn('7秒，',p)
        self.assertIn('左肩',p)
        self.assertIn('暗红面皮',p)
        self.assertIn('11.5–12秒',p)
        self.assertTrue(json.loads((self.dest/'acting.input.json').read_bytes())['people']['@p1']['task']['eyes'])
    def test_full_featured_pass(self):
        self.build(duel(),compat.SOURCE,full=True)
        self.assertEqual((self.dest/'out/take.prompt.txt').read_text().strip(),(self.dest/'prompt.txt').read_text().strip())
    def test_grab_with_speech(self):
        d=duel()
        d['shots'][1].update(fight='grab',do=['A grasps the sleeve, B stops','甲攥住乙的袖口，乙停步'])
        r,p=self.build(d,compat.SOURCE.replace('挥拳打中乙的拳套','攥住乙的袖口'))
        self.assertEqual(p.count('乙停步'),1)
    def test_cast_change_and_missing_story(self):
        for k in ('stakes','peak','subtext','direction','look','mood'):
            d=duel()
            d['overview'].pop(k)
            with self.subTest(k=k),self.assertRaisesRegex(ValueError,'overview'):self.build(d,compat.SOURCE)
    def test_turn_taking(self):
        d=duel()
        s=d['shots'][0]
        s.update(t=6,peak=True,events=[dict(at=1,text='脚掌贴紧软垫')],sounds=[dict(at=2.3,text='鞋底摩擦声')],moves=[dict(at=0,until=.8,text='向左轻摇')])
        del s['listen'],s['listen_at']
        s['say']=[dict(who=a,to=b,line=txt,at=i+1,until=i+1.8,how=['softly','轻声说'],listen_at=i+1.9,listen=['the listener pauses',b+'先停住']) for i,(a,b,txt) in enumerate([('甲','乙','Wait.'),('乙','丙','Go.'),('丙','甲','Done.')])]
        d.update(speech='English',end_at=5,dur=6,shots=[s])
        d['people']['丙']=actor('丙')
        d['cast']['丙']=26
        r,p=self.build(d,'甲: Wait. 乙: Go. 丙: Done.')
        for v in ('甲先停住','乙先停住','丙先停住','Wait.','Go.','Done.'):self.assertEqual(p.count(v),1)
        self.assertEqual(r['timing']['dialogue_groups'][0]['turns'],[.2,.2])
        self.assertLess(p.index('鞋底摩擦声'),p.index('丙先停住'))
    def test_bad_speaker_time_lines(self):
        for patch in (dict(who='乙',to='甲'),dict(line='走吗？'),dict(at=2),dict(until=4),dict(group=3)):
            d=duel()
            d['shots'][0]['say'].update(patch)
            with self.subTest(data=patch),self.assertRaises(ValueError):self.build(d,compat.SOURCE)
    def test_unquoted_dialogue_cannot_drop(self):
        with self.assertRaisesRegex(ValueError,'dialogue cue'):self.build(art(),'Jin: Come back!')
    def test_title_tags(self):
        d=art()
        d['references']={'@tag2':'远景','@tag1':'主体'}
        d['shots'][0]['do']='@tag1 旗面受到一股风，@tag2 远景渐暗，杆身写着“起风”'
        d['non_dialogue']=[dict(text='起风',reason='旗杆文字')]
        d['keep']=['“起风”']
        r,p=self.build(d,'@tag2 @tag1 旗杆文字“起风”。')
        self.assertEqual(r['reference_order'],['@tag1','@tag2'])
        self.assertFalse(r['calls'])
    def test_invalid_event(self):
        d=art()
        d['shots'][0]['events'][0]['until']=4
        with self.assertRaisesRegex(ValueError,'events'):self.build(d)
    def test_action_cut(self):
        d=dict(art(),end_at=3,cut_on_action=True)
        r,p=self.build(d)
        self.assertEqual(r['timing']['hold'],0)
        self.assertIn('3秒，旗角留在杆顶',p)
    def test_no_fake_grapple(self):
        with self.assertRaisesRegex(ValueError,'fight card'):
            self.build(art(),'甲推搡乙，乙抓住甲的手腕。')
    def test_no_overwriting_agent_draft(self):
        d=duel()
        frozen=deepcopy(d)
        self.build(d,compat.SOURCE)
        self.assertEqual(d,frozen)
    def test_untimed_dialogue(self):
        d=duel()
        del d['shots'][0]['say']['until']
        with self.assertRaisesRegex(ValueError,'say.until'):self.build(d,compat.SOURCE)
    def test_contact_time_conflict(self):
        d=duel()
        d['shots'][1]['t']=2.5
        with self.assertRaisesRegex(ValueError,'K-WINDOW'):self.build(d,compat.SOURCE)
    def test_studio_unmodified_alias(self):
        d=art()
        d['style']=d.pop('style_prefix')
        r,p=self.build(d)
        self.assertEqual(p.splitlines()[0],d['style'])
    def test_no_fake_actor(self):
        with self.assertRaisesRegex(ValueError,'turning shot|want|same names'):
            self.build(dict(art(),cast={'无':None}))
    def test_silent_collision(self):
        d=art()
        d['shots'][0]['sounds']=[dict(at=2,text='尖鸣')]
        with self.assertRaisesRegex(ValueError,'silent'):self.build(d)
    def test_hold(self):
        with self.assertRaisesRegex(ValueError,'end_at'):self.build(dict(art(),end_at=3))
if __name__=='__main__':unittest.main()
