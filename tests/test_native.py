"""Offline regression of single-session Quick and its native scene writer."""
import sys, os, json, tempfile, unittest, subprocess, hashlib
from pathlib import Path
from unittest.mock import patch
from copy import deepcopy
TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS))
from native_samples import talk, empty, duel, request, duel_request

PKG = TESTS.parent
ENTRY = PKG / 'skills/cinedance-direct/scripts/quick.py'
ENGINE = PKG / 'skills/cinedance-scene/scripts/g40.py'
sys.path[:0] = [str(ENTRY.parent), str(ENGINE.parent)]
import quick, native, g40


class QuickNative(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dest = Path(self.tmp.name) / 'result'
        self.d = talk()
        self.ln = self.d['acting']['beats'][1]['say']

    def build(self, raw=request, spec=None, suffix=''):
        spec=self.d if spec is None else spec
        before=deepcopy(spec)
        root=self.dest.with_name('result'+suffix)
        r=quick.run(raw, spec, root)
        self.assertEqual(spec,before)
        for file,h in r['files'].items():
            self.assertEqual(hashlib.sha256((root/file).read_bytes()).hexdigest(),h)
        self.assertEqual([i['required'] for i in r['shots']], [i['executed'] for i in r['shots']])
        base=root/'out'/spec['id']
        doc=(root/'prompt.txt').read_bytes()
        self.assertEqual(doc,base.with_suffix('.prompt.txt').read_bytes())
        self.assertEqual(doc.decode(),json.loads(base.with_suffix('.payload.json').read_text())['prompt'])
        self.assertEqual(r['blocks'],json.loads(base.with_suffix('.resolved.json').read_text())['blocks'])
        self.assertEqual((r['mode'],r['writer'],r['draft_format']),('scene','v2','scene'))
        return r,doc.decode()

    def fails(self, raw=request, spec=None):
        with self.assertRaises(ValueError):
            quick.run(raw,self.d if spec is None else spec,self.dest)
        self.assertFalse(self.dest.exists())

    def test_one_build_one_writer_and_one_acting(self):
        with patch.object(g40,'build_one',wraps=g40.build_one) as engine, \
             patch.object(g40.WR,'write',wraps=g40.WR.write) as writer, \
             patch.object(g40.AP,'run_builder',wraps=g40.AP.run_builder) as act, \
             patch.object(quick,'render',side_effect=AssertionError), \
             patch.object(quick,'execute',side_effect=AssertionError):
            r,p=self.build()
            self.assertEqual((engine.call_count,writer.call_count,act.call_count),(1,1,1))
            self.assertEqual(list(r['blocks']),['STYLE','STORY','PICTURES','LINES','SHOTS','CLOSE'])
            self.assertFalse((self.dest/'shots.json').exists())
            self.assertNotIn('studio',sys.modules)

    def test_skip_cannot_pass(self):
        with patch.dict(os.environ,{'SCENE_ACTING':'hand'}):
            self.fails()

    def test_writer_failure_cannot_pass(self):
        with patch.object(g40.WR,'write',side_effect=ValueError('broken')):
            self.fails()

    def test_cli_and_native_replay(self):
        base=Path(self.tmp.name)
        (base/'request.txt').write_text(request)
        (base/'spec.json').write_text(json.dumps(self.d))
        subprocess.run([sys.executable,'-IB',ENTRY,'request.txt','spec.json','--out','result'],cwd=base,check=True,capture_output=True)
        subprocess.run([sys.executable,'-IB',ENGINE,'build','result/spec.json','--fresh','--out','again'],cwd=base,check=True,capture_output=True)
        self.assertEqual((base/'again/ring.prompt.txt').read_bytes(),(self.dest/'prompt.txt').read_bytes())

    def test_empty_light_silent(self):
        d=empty();r,p=self.build('海堤上红旗卷到杆顶，全程静音。',d)
        self.assertEqual(r['workflow'],'direct')
        self.assertEqual(r['calls'],[])
        self.assertIn(d['place']['light'],p)
        self.assertNotIn('LINES',r['blocks'])
        self.assertEqual(json.loads((self.dest/'out/tide.settings.json').read_text())['audio'],'off')

    def test_reference_and_voice(self):
        self.d['people']['@a']['sheet']='@a'
        self.d['place']['card']='@room'
        self.d['things']={'glove':dict(name='拳套',sheet='@glove')}
        self.d['beats'][0]['thing']='glove'
        self.d['refs']=[dict(tag='@look',role='look',what='仅保留相对明暗')]
        r,p=self.build('按 @a 身份，地点 @room ，色阶 @look ，道具 @glove 。\n'+request)
        self.assertEqual(set(r['reference_order']),{'@a','@room','@look','@glove'})
        self.assertIn('仅保留相对明暗',p)
        self.assertNotIn('@b',p)
        self.assertIn('音色干而短',p)

    def test_attachment_aliases(self):
        for n, tag in enumerate(('@图1', '@图片1', '@lead-x', '@ActorA')):
            with self.subTest(tag=tag):
                d=talk()
                d['people']['@a']['sheet']=tag
                d['beats'][0]['do']='@a 抬眼，一直看到对侧。'
                r,p=self.build('沿用 '+tag+' 的人物身份。\n'+request,d,str(n))
                self.assertEqual(r['reference_order'],[tag])
                self.assertNotIn('@a',p)
                self.assertNotIn('CDLocked',p)
                self.assertTrue(all(tag in section for section in p.split('\n\n')[1:-1]))

    def test_fractional_contact_time(self):
        d=duel()
        d['beats'][0]['t']=2.75
        d['beats'][1]['t']=3.25
        r,p=self.build(duel_request.replace('3秒，','2.75秒，').replace('3–6秒','2.75–6秒'),d)
        self.assertIn('1.85秒时',p)
        self.assertIn('镜头1（0–2.75秒）',p)

    def test_code_fingerprints(self):
        r,p=self.build()
        for code in ('quick.py','native.py','acting_pass.py','acting_build.py','writer.py','g40.py'):
            self.assertTrue(any(k.endswith('/'+code) for k in r['code']))
        self.assertNotIn('studio.py',[Path(k).name for k in r['code']])

    def test_aliased_engine_receipt(self):
        alias=Path(self.tmp.name)/'alias'
        alias.symlink_to(ENGINE.parent, target_is_directory=True)
        with patch.object(g40,'__file__',str(alias/'g40.py')):
            r,_=self.build()
        self.assertEqual(r['code']['skills/cinedance-scene/scripts/g40.py'],hashlib.sha256(ENGINE.read_bytes()).hexdigest())

    def test_explicit_direction_preserved_while_speaking(self):
        self.d['blocking']={'start':{'@b':{'at':[-.75,5],'faces':90},'@a':{'at':[.75,5],'faces':90}}}
        r,_=self.build()
        diag=json.loads((self.dest/'out/ring.resolved.json').read_text())
        self.assertFalse(any(x[1]=='B-BACKS' for x in diag['fixes']))
        self.assertTrue(any('B-BACKS shot 2' in x and '@a' in x for x in r['checks']))

    def test_no_actor_on_title(self):
        d=empty()
        d['delivery']={'non_dialogue':[{'text':'等风','reason':'画内字'}]}
        d['beats'][0]['do']='旗面扬起，露出“等风”两个字。'
        r,p=self.build('旗面上写着“等风”，没有对白。',d)
        self.assertFalse(r['calls'])
        self.assertIn('等风',p)
        self.assertNotIn('LINES',r['blocks'])

    def test_no_fake_refs(self):
        self.d['people']['@a']['sheet']='@made_up'
        self.fails()

    def test_dropped_ref(self):
        self.fails('@location \n'+request)

    def test_dialogue_once(self):
        r,p=self.build()
        self.assertNotIn('@',p)
        self.assertEqual(r['workflow'],'compiler')
        for line in self.ln:
            self.assertEqual(p.count(line['line']),1)
            self.assertIn(line['listen'][1],p)
            self.assertIn(line['how'][1],p)
        self.assertIn('3.25–4.3秒',p)
        self.assertIn('4.45–5.6秒',p)
        self.assertNotIn('每句台词前后',p)
        self.assertEqual(len(r['timing']['dialogue_groups']),1)
        self.assertFalse(any('GROUP-GAP' in c or 'LINE-GAP' in c for c in r['checks']))

    def test_same_line_twice_intentional(self):
        self.ln[1]['line']='还来吗？'
        r,p=self.build(request.replace('明天走。','还来吗？'))
        self.assertEqual(p.count('还来吗？'),2)

    def test_cued_speaker_swap(self):
        self.ln[0]['who'],self.ln[0]['to']='@b','@a'
        self.fails()

    def test_duplicate_in_shot(self):
        self.d['beats'][1]['do']+='甲问“还来吗？”'
        self.fails()

    def test_unquoted_dropped_speech(self):
        self.ln.pop()
        self.fails('甲：还来吗？\n乙：明天走。')

    def test_group_gaps(self):
        self.ln[1]['group']=2
        r,p=self.build()
        g=r['timing']['dialogue_groups']
        self.assertEqual([g[0]['after'],g[1]['before']],[0.15,0.15])
        self.assertTrue(any('CD-GROUP-GAP' in c for c in r['checks']))

    def test_overlap(self):
        self.ln[1]['t']=4.1;self.fails()

    def test_late_listener(self):
        self.ln[0]['listen'][0]=7.3;self.fails()

    def test_reaction_missing(self):
        self.ln[1].pop('listen');self.fails()

    def test_decimal_cut(self):
        r,p=self.build()
        self.assertIn('镜头2（2.25–7秒）',p)
        self.assertEqual([x['end'] for x in r['shots']],[2.25,7,9])
        self.assertIn('2.25–7',(self.dest/'out/ring.report.txt').read_text())

    def test_enter_visible_only_from_authorized_shot(self):
        self.d['place']['plan']={'marks':{'entry':{'at':[-2,5],'zh':'入口','exit':True}}}
        self.d['blocking']={'start':{'@b':{'at':'off','beyond':'entry'},'@a':{'at':[.75,5]}},
                            'moves':[{'who':'@b','enter':'entry','to':[-.75,5],'t0':2.3,'t1':3.2,'faces':'@a'}]}
        self.d['beats'][1]['do']='乙从左侧入口进来，走到甲跟前。'
        r,p=self.build(request.replace('，乙在原地','').replace('7秒，甲问','7秒，乙走进来，甲问'))
        self.assertNotIn('@b',r['shots'][0]['in_frame'])
        self.assertIn('@b',r['shots'][1]['in_frame'])
        self.assertEqual(p.count('进来'),1)

    def test_precise_actor_and_sound(self):
        self.d['acting']['beats'][0].update(by=[1.65,'A turns to B','甲转头看乙。'],why=['to find an answer','想要一句答复'],sfx=['a shoe scuffs','鞋底轻擦。'])
        r,p=self.build()
        self.assertIn('1.65秒',p)
        self.assertIn('甲的视线停在对方肩膀上方',p)
        self.assertIn('鞋底轻擦',p)

    def test_conflicting_window(self):
        self.fails(request.replace('2.25秒','2.3秒'))

    def test_changed_duration(self):
        self.fails(request.replace('9秒。','8秒。'))

    def test_locked_aspect(self):
        self.fails('拍成 4:3\n'+request)

    def test_changed_count(self):
        self.fails(request+'\n镜头四：灯灭。')

    def test_missing_tasks(self):
        del self.d['acting']['people']['@b']['task']['eyes'];self.fails()

    def test_tactic_only_changes_story(self):
        a,p=self.build()
        self.d['acting']['people']['@a']['task']['tactic']=['Make him wait','专等对方先抬手']
        b,q=self.build(suffix='2')
        self.assertIn('专等对方先抬手',q)
        self.assertEqual([k for k,v in b['blocks'].items() if v!=a['blocks'][k]],['STORY'])

    def test_treatment_local_look(self):
        r,p=self.build()
        self.assertIn(self.d['treatment']['look'],p)
        self.assertIn(self.d['place']['light'],p)

    def test_short_style(self):
        self.d['style_prefix']='Style：真人实拍。';self.fails()

    def lit(self):
        self.d['medium']='photo'
        self.d['style_prefix']='Style：写实实拍，灰蓝偏冷，反差适中，深色里还有细颗粒。'
        self.d['place']['light']='长条天窗开在靠东墙的屋顶上。'
        self.d['treatment']['look']='墨蓝短衫和暗红短衫隔着一道灰白的垫缝。'
        for b,light in zip(self.d['beats'],[
            '亮边停在甲的眉弓，眼窝深处的瞳孔依然可见。',
            '两人相对的面颊都接到垫面反光，唇线从暗处浮出来。',
            '衣袖朝上的一道褶子发白，指节还在半影里。']):
            b['light']=light
        return self.d

    def test_photographic_scene_prefix_and_local_exposure(self):
        d=self.lit();r,p=self.build()
        self.assertEqual(p.split('\n\n')[0],d['style_prefix'])
        self.assertIn(d['place']['light'],p.split('\n\n')[1])
        self.assertEqual(p.count(d['place']['light']),1)
        lines=[line for line in p.splitlines() if line.startswith(('镜头1','镜头2','镜头3'))]
        for i,b in enumerate(d['beats']):
            self.assertEqual(p.count(b['light']),1)
            self.assertIn(b['light'],lines[i])
            self.assertEqual(b['light'],r['shots'][i]['light'])
            self.assertLess(lines[i].index(b['composition']),lines[i].index(b['light']))
        self.assertNotIn('Lighting：',p)

    def test_change_light_only_changes_its_shot(self):
        d=self.lit();a,x=self.build()
        d['beats'][1]['light']='两人唇线明暗相接，颈窝仍压在影子里。'
        b,y=self.build(suffix='2')
        self.assertEqual([k for k in b['blocks'] if a['blocks'][k]!=b['blocks'][k]],['SHOTS'])
        self.assertEqual(len(x.splitlines()),len(y.splitlines()))
        changed=[v for u,v in zip(x.splitlines(),y.splitlines()) if u!=v]
        self.assertEqual(len(changed),1)
        self.assertTrue(changed[0].startswith('镜头2'))
        self.assertEqual(a['timing'],b['timing'])
        self.assertEqual(a['calls'],b['calls'])

    def test_change_style_only_changes_first_paragraph(self):
        d=self.lit();a,x=self.build()
        d['style_prefix']='Style：黑白实拍，高光细软，暗部可见一层细砂状颗粒。'
        b,y=self.build(suffix='2')
        self.assertNotEqual(x,y)
        self.assertEqual(x.split('\n\n')[1:],y.split('\n\n')[1:])
        self.assertEqual([k for k in b['blocks'] if a['blocks'][k]!=b['blocks'][k]],['STYLE'])

    def test_source_only_changes_story(self):
        d=self.lit();a,x=self.build()
        d['place']['light']='屋顶东段有一扇磨砂天窗。'
        b,y=self.build(suffix='2')
        self.assertNotEqual(x,y)
        self.assertEqual([k for k in b['blocks'] if a['blocks'][k]!=b['blocks'][k]],['STORY'])

    def test_locked_prefix_with_local_lights(self):
        d=self.lit();d['style_prefix']='STYLE：高反差。Lighting：右侧有暖光。LUT-4'
        d['delivery']={'style_source':'request.txt','style_verbatim':True}
        _,p=self.build('保留以下前缀 '+d['style_prefix']+'\n'+request)
        self.assertEqual(p.split('\n\n')[0],d['style_prefix'])
        for b in d['beats']:self.assertIn(b['light'],p)

    def test_locked_and_omitted_story_keep_source(self):
        d=self.lit()
        d['delivery']={'story_source':'request.txt','story_verbatim':'两人隔着一道线。', 'non_dialogue':[{'text':'两人隔着一道线。','reason':'逐字场景原文'}]}
        _,p=self.build('场景原文：两人隔着一道线。\n'+request)
        self.assertEqual(p.split('\n\n')[1],d['delivery']['story_verbatim'])
        self.assertEqual(p.count(d['place']['light']),1)
        d['delivery']={'omit_story':'用户希望仅输出分镜与设定。'}
        _,q=self.build('省略场景叙述。\n'+request,suffix='2')
        self.assertEqual(q.count(d['place']['light']),1)
        self.assertNotIn(d['treatment']['look'],q)

    def test_lighting_stays_out_of_new_style(self):
        d=self.lit();d['style_prefix']+='Lighting：左边是顶灯。'
        self.fails()
        d['style_prefix']='Style：低反差，暗部细腻。'+d['beats'][1]['light']
        self.fails()
        d['style_prefix']='Style：低反差，暗部细腻。'+d['place']['light']
        self.fails()

    def test_dark_and_glow_cues_not_filled_on_unchanged_angle(self):
        d=self.lit();del d['beats'][1]['light']
        self.fails()
        d['beats'][1]['light_hold']='同一机位衔接，沿用前镜曝光，亮暗没有变化。'
        r,p=self.build()
        self.assertEqual([row['n'] for row in r['shots'] if row.get('light')],[1,3])
        self.assertEqual(p.count(d['beats'][0]['light']),1)

    def test_local_light_no_duplicate_or_blank(self):
        d=self.lit();b=d['beats'][0];b['composition']+=b['light']
        self.fails()
        for val in ['',None,'。','半亮\n半暗',{'text':'半明半暗'}]:
            b['light']=val
            self.fails()

    def test_local_light_survives_alias(self):
        d=self.lit();d['people']['@a']['sheet']='@lead-x'
        d['beats'][0]['light']='一道柔光擦过 @a 的眉弓。'
        _,p=self.build('人物沿用 @lead-x 。\n'+request)
        self.assertIn('一道柔光擦过 @lead-x 的眉弓',p)
        self.assertNotIn('@a',p)

    def test_card_source_palette_and_placement(self):
        d=self.lit();d['place']['card']='@ring'
        d['place']['light']={'key':{'type':'lamp','what':'横贯屋顶的乳白灯管','place':'靠近东边墙根的正上方','colour':'冷白色','az':0,'el':'overhead','lands':'光斑落在软垫中央'},'palette':'深蓝和暗红'}
        _,p=self.build('沿用 @ring 的光和布局。\n'+request)
        for phrase in ['横贯屋顶的乳白灯管','靠近东边墙根的正上方','冷白色','光斑落在软垫中央','深蓝和暗红']:
            self.assertEqual(p.count(phrase),1)
        self.assertIn('@ring',p.split('\n\n')[1])

    def test_drawn_wordless_no_photo_columns(self):
        d=empty();d['style_prefix']='Style：水彩平涂，偏冷的浅灰，色块交叠处仍透出纸纹。'
        d['beats'][0]['light']='亮面留白，背面只压一层蓝灰。'
        _,p=self.build('一面小旗在海堤上，静音。',d)
        self.assertIn(d['beats'][0]['light'],p)
        self.assertNotIn('Lighting：',p)

    def test_fight_keeps_contact_and_specific_light(self):
        d=duel();d['style_prefix']='Style：二维手绘，赭灰调，铅笔痕迹随轮廓轻微起伏。'
        d['beats'][0]['light']='拳套上缘留出一道白，接触面可见。'
        r,p=self.build(duel_request,d)
        self.assertEqual(p.count(d['beats'][0]['light']),1)
        self.assertIn('fight',r['shots'][0]['executed'])
        self.assertIn('acting',r['shots'][0]['executed'])
        self.assertIn('拳套',p)

    def test_short_locked_style_story(self):
        self.d.update(style_prefix='高反差，冷色',delivery={'style_source':'request.txt','style_verbatim':True,'story_source':'request.txt','story_verbatim':'两个朋友。'})
        r,p=self.build('画面风格：“高反差，冷色”\n场景概述：“两个朋友。”\n'+request)
        self.assertTrue(p.startswith('高反差，冷色\n\n两个朋友。\n'))

    def test_omitted_only_if_requested(self):
        self.d.pop('style_prefix')
        self.d['delivery']={'omit_style':'原文要求省略风格','omit_story':'原文要求省略整场'}
        r,p=self.build('请省略风格和整场段落。\n'+request)
        self.assertNotIn('STORY',r['blocks'])
        self.assertNotIn('STYLE',r['blocks'])

    def test_control_exact(self):
        self.d['delivery']={'keep':['LOCK-EXACT .23']};self.d['continuity']+='LOCK-EXACT .23'
        self.assertIn('LOCK-EXACT .23',self.build('请保留 LOCK-EXACT .23\n'+request)[1])

    def test_dropped_control(self):
        self.d['delivery']={'keep':['LOCK-EXACT']};self.fails('请保留 LOCK-EXACT\n'+request)

    def test_both_specialists(self):
        r,p=self.build(duel_request,duel())
        self.assertEqual([c['skill'] for c in r['calls']],['cinedance-acting','cinedance-fight'])
        self.assertEqual(r['calls'][1]['shots'],[1,3])
        self.assertEqual(p.count('打中乙的拳套'),1)
        self.assertIn('1.85秒时',p)
        self.assertIn('前臂稍向后让',p)
        self.assertIn('7.3秒时甲右手一把抓住乙左腕',p)
        self.assertEqual(p.count('还来吗？'),1)
        self.assertNotIn('手靶',p)

    def test_contact_outside(self):
        d=duel();d['beats'][0]['exchange']['blows'][0]['t']=3.2
        self.fails(duel_request,d)

    def test_no_contact_bypass(self):
        d=duel();d['beats'][0].pop('exchange');d['beats'][0]['do']='甲出拳。'
        self.fails(duel_request,d)

    def test_no_overwrite(self):
        self.dest.mkdir()
        (self.dest/'memo').write_text('untouched')
        with self.assertRaises(ValueError):quick.run(request,self.d,self.dest)
        self.assertEqual((self.dest/'memo').read_text(),'untouched')

    def test_no_id_path(self):
        self.d['id']='../elsewhere'
        self.fails()

    def test_broken_style(self):
        del self.d['style_prefix'];self.fails()


if __name__=='__main__':unittest.main(verbosity=2)
