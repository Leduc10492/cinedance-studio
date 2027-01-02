"""Portable, offline checks for project selection, frozen bindings and local platform plans."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import hashlib
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCENE = ROOT / 'skills/cinedance-scene/scripts'
DIRECT = ROOT / 'skills/cinedance-direct/scripts'
sys.path[:0] = [str(SCENE), str(DIRECT), str(ROOT / 'tests')]
import asset_registry as ar
from native_samples import request, talk


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(ar.encode(value))
    return path


class Assets(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.p = self.tmp / '影片'
        self.p.mkdir()
        self.q = self.p / 'scenes' / '测试'
        self.q.mkdir(parents=True)
        self.sc = self.q / 'scene.json'
        self.src = self.q / 'request.txt'
        self.src.write_text(request)
        self.d = talk()
        people = self.d.pop('people')
        people['@a']['costumes'] = {'snow': {'text': '黑色冬衣'}}
        people['@a']['states'] = {'wet': {'text': '浑身湿透'}}
        place = self.d['place']
        self.d.update(cast=['@a', '@b'], place='gym', costume={'@a': 'snow'})
        bible = dict(people={'@b': people['@b'], '@a': people['@a']}, places={'gym': place},
                     things={'hat': dict(name='帽子', design='卷边毛线帽')}, style=self.d.pop('style_prefix'))
        write(self.p/'bible.json', bible)
        (self.p/'00-project.md').write_text('# 小片\n## 导演笔记\n原文。\n')
        for name in ('snow', 'snow2', 'rain', 'a', 'b', 'gym', 'hat'):
            (self.p/(name+'.png')).write_bytes(name.encode())
        self.reg('init', '--higgsfield-root-id', 'root-1', '--libtv-project-id', 'canvas-1')
        self.change([dict(owner=owner, source=name+'.png', status='approved') for owner, name in
                     [('people.@a', 'a'), ('people.@a.costumes.snow', 'snow'), ('people.@b', 'b'),
                      ('places.gym', 'gym'), ('things.hat', 'hat')]])
        self.scope = dict(kind='project', project_root_id='root-1')
        self.selected = '@a_snow'
        self.files = [self.p/n for n in ('assets.json', 'bible.json', '00-project.md')]

    def reg(self, action, *args):
        return ar.main([action, str(self.p), *map(str, args)])

    def change(self, change):
        return self.reg('register', write(self.q/'selection.json', change))

    def sync(self, reply, *args):
        return self.reg('sync', write(self.q/'read-back.json', reply), *args)

    def update(self):
        self.change(dict(tag=self.selected, status='approved', source='snow2.png', expected_version='v1'))

    def cli(self, script, *args, code=0):
        call = subprocess.run([sys.executable, '-IB', str(script), *map(str, args)],
                              cwd=self.tmp, capture_output=True, text=True)
        self.assertEqual(call.returncode, code, (call.stdout+call.stderr)[-750:])
        return call.stdout+call.stderr

    def get(self):
        return ar.locate(self.q, required=True)

    def quick(self, name='one'):
        write(self.sc, self.d)
        dest = self.q / name
        self.cli(DIRECT/'quick.py', self.src, self.sc, '--out', dest)
        return dest, ar.read(dest/'receipt.json')

    def pass_clip(self, text='@a_snow 走进 @gym 。'):
        spec = write(self.sc, dict(id='clip', mode='pass', lang='zh', dur=5, aspect='16:9', brief=text))
        self.cli(SCENE/'g40.py', 'build', spec, '--fresh')
        return spec

    def test_old_project_style_needs_separation_or_a_confirmed_lock(self):
        bible = self.get().bible
        old = bible['style'] + 'Lighting：靠窗处有侧光。LUT：snow.cube。'
        write(self.p/'bible.json', dict(bible, style=old))
        before = (self.p/'bible.json').read_bytes()
        def rejected():
            return self.cli(DIRECT/'quick.py', self.src, write(self.sc, self.d), '--out', self.q/'bad', code=1)
        self.assertIn('CD-PHOTOGRAPHY', rejected())
        self.d['style_prefix'] = bible['style']
        self.assertIn('preserve inherited control', rejected())
        self.d['style_prefix'] += 'LUT：snow.cube。'
        _, result = self.quick('revised')
        self.assertEqual(result['opening']['style'], 'inherited')
        self.assertEqual((self.q/'revised/prompt.txt').read_text().split('\n\n')[0], self.d.pop('style_prefix'))
        self.d['delivery'] = dict(style_verbatim=True)
        _, result = self.quick('locked')
        self.assertEqual(result['opening']['style'], 'verbatim')
        self.assertEqual((self.q/'locked/prompt.txt').read_text().split('\n\n')[0], old)
        self.assertEqual((self.p/'bible.json').read_bytes(), before)

    def test_autofill_order_aliases_and_reopen(self):
        self.d['beats'][0]['do']='@a 抬眼，一直看到对侧。'
        dest, receipt = self.quick()
        doc = ar.read(dest/'spec.json')
        self.assertNotIn('bible', doc)
        self.assertEqual(doc['people']['@a']['sheet'], self.selected)
        self.assertNotIn('states', doc['people']['@a'])
        self.assertNotIn('hat', doc.get('things', {}))
        self.assertEqual(receipt['reference_order'], ['@b', self.selected, '@gym'])
        snap = receipt['asset_snapshot']
        self.assertEqual(snap, self.get().snapshot(receipt['reference_order']))
        self.assertEqual(snap['bindings'][self.selected]['file'], 'refs/char_a_snow_image_v1.png')
        self.assertNotRegex((dest/'prompt.txt').read_text(), r'@a(?![\w-])')
        self.assertEqual(ar.read(dest/'out'/(doc['id']+'.settings.json'))['asset_snapshot'], snap)
        self.assertEqual(doc['style_prefix'], self.get().bible['style'])
        self.assertFalse(doc['delivery']['style_verbatim'])
        self.assertEqual(receipt['opening']['style'], 'inherited')
        self.assertEqual((dest/'prompt.txt').read_text().split('\n\n')[0], doc['style_prefix'])
        self.assertEqual(self.reg('show', '@a')['assets'][0]['tag'], '@a')
        self.assertEqual(len(self.reg('show', '@a')['assets']), 1)
        self.assertEqual(len(self.reg('show', '甲')['assets']), 2)
        self.assertEqual(self.reg('show', '@a_snow')['assets'][0]['owners'], ['people.@a.costumes.snow'])
        self.update()
        self.cli(SCENE/'g40.py', 'deliver', dest/'spec.json', '--allow-stale', code=3)
        d2, r2 = self.quick('two')
        self.assertEqual((dest/'prompt.txt').read_bytes(), (d2/'prompt.txt').read_bytes())
        self.assertEqual(r2['asset_snapshot']['bindings'][self.selected]['version'], 'v2')
        self.assertEqual(ar.read(dest/'receipt.json')['asset_snapshot'], snap)

    def test_full_implicit_bible_and_changed_call(self):
        from copy import deepcopy
        full = deepcopy(self.d)
        full.pop('quick', None)
        full['beats'][0]['do']='@a 抬眼，一直看到对侧。'
        spec = write(self.sc, full)
        out = self.q/'out'
        g = SCENE/'g40.py'
        self.cli(g, 'build', spec, '--fresh')
        self.cli(g, 'deliver', spec)
        name = full['id']
        original = ar.read(out/(name+'.final.settings.json'))
        self.assertEqual(original['references'], ['@b', self.selected, '@gym'])
        old_text = (out/(name+'.final.prompt.txt')).read_text()
        self.assertEqual(set(re.findall(r'@[a-z_]+',old_text)),set(original['references']))
        self.update()
        self.cli(g, 'deliver', spec, '--allow-stale', code=3)
        self.cli(g, 'build', spec, '--fresh')
        self.assertEqual(old_text, (out/(name+'_v2.prompt.txt')).read_text())
        changed = ar.read(out/(name+'_v2.settings.json'))
        self.assertEqual(changed['asset_snapshot']['bindings'][self.selected]['version'], 'v2')
        self.assertEqual(original, ar.read(out/(name+'.final.settings.json')))
        self.cli(SCENE/'hf_request.py',spec,'--latest', code=3)
        self.cli(g, 'deliver', spec)
        self.assertEqual(changed, ar.read(out/(name+'.final.settings.json')))
        self.assertIn('../../bible.json', (out/(name+'_v2.spec.md5')).read_text())

    def test_missing_and_unselected_images(self):
        self.change(dict(owner='people.@a.states.wet', source='rain.png'))
        r = self.get()
        self.assertFalse(r.active('@a_wet'))
        self.assertNotIn('people.@a.states.wet', r.links)
        self.assertRaises(ar.AssetError, r.quick, dict(cast=['@a'],state={'@a':'missing'}))
        self.change(dict(owner='people.@a.states.wet', source='rain.png', status='approved'))
        doc,tags=self.get().quick(dict(cast=['@a'], state={'@a':'wet'},props={'hat':{}}))
        self.assertEqual(tags,['@a_wet','@hat'])
        self.assertEqual(doc['things']['hat']['sheet'],'@hat')
        self.assertEqual(self.get().snapshot(['@missing'])['bindings']['@missing']['status'],'unbound')

    def test_pending_unrelated_asset_and_noop_keep_snapshot(self):
        old = self.get().snapshot([self.selected])
        self.change(dict(tag=self.selected, source='snow2.png'))
        self.change(dict(tag='@b', status='approved', source='rain.png', expected_version='v1'))
        self.assertEqual(old, self.get().snapshot([self.selected]))
        self.assertEqual(self.get().candidates(self.selected)[0]['id'], 'c01')
        self.update()
        item = self.get().active(self.selected)
        self.assertEqual(len(item['history']), 1)
        self.assertEqual(item['history'][0]['version'], 'v1')
        self.assertEqual(item['candidates'][0]['status'], 'approved')
        self.assertNotIn('candidates', item['history'][0])
        self.assertTrue((self.p/item['history'][0]['file']).is_file())
        self.assertEqual(self.files[2].read_text().count(ar.START), 1)
        self.assertTrue(self.files[2].read_text().startswith('# 小片\n## 导演笔记\n原文。\n'))
        self.assertRaises(ar.AssetError, self.update)
        self.assertRaises(ar.AssetError, self.change, dict(tag=self.selected, status='approved',
                          source='snow2.png', expected_version='v2'))

    def test_multiple_pending_stable_ids_and_fresh_commands(self):
        baseline = self.get().snapshot(['@hat'])
        before = self.files[1].read_bytes()
        changes = [dict(owner='things.hat', source=name + '.png', note=note)
                   for name, note in [('rain', '深灰色'), ('snow2', '米白色')]]
        ids = self.change(changes)['results']
        self.assertEqual([x['id'] for x in ids], ['c01','c02'])
        self.assertEqual(self.change(changes)['results'], ids)
        self.assertEqual(self.files[1].read_bytes(), before)
        self.assertEqual(self.get().snapshot(['@hat']), baseline)
        self.assertNotIn('candidates', self.reg('show','帽子')['assets'][0])
        self.assertIn('待选 2', self.files[2].read_text())
        rows = self.reg('show','@hat','--candidates')['assets'][0]['candidates']
        self.assertEqual([r['note'] for r in rows], ['深灰色','米白色'])
        (self.p/'snow2.png').write_bytes(b'another render')
        self.assertRaises(ar.AssetError,self.reg,'select','@hat','c02')
        self.cli(SCENE/'asset_registry.py', 'select', self.p, '@hat','c02','--approve')
        updated = self.get().active('@hat')
        self.assertEqual((updated['file'],updated['version']), ('refs/prop_hat_v2.png','v2'))
        self.assertEqual((self.p/updated['file']).read_bytes(), b'snow2')
        self.assertEqual(updated['history'], [{k:v for k,v in baseline['bindings']['@hat'].items() if k != 'owners'}])
        show = self.reg('show','@hat','--history','--candidates')['assets'][0]
        self.assertEqual(show['history'][0]['version'],'v1')
        self.assertEqual(show['candidates'][1]['version'],'v2')
        self.assertNotIn('candidates', self.get().snapshot(['@hat'])['bindings']['@hat'])
        self.assertRaisesRegex(ar.AssetError,'older version',self.reg,'select','@hat','c01','--approve')
        self.assertRaises(ar.AssetError,self.reg,'select','@hat','c02','--approve')
        self.assertEqual(self.files[1].read_bytes(), before)
        self.reg('reject','@hat','c01')
        self.assertEqual(self.get().candidates('@hat')[0]['status'], 'rejected')
        self.assertEqual(self.change(changes[0])['results'][0]['id'], 'c03')

    def test_new_prop_pending_lookup_reject_and_digest(self):
        b = self.get().bible
        b['things']['ring'] = dict(name='小戒指', scale='小指粗')
        write(self.files[1], b)
        self.change([dict(owner='things.ring', file=f+'.png') for f in ('snow2','rain')])
        row = self.reg('show','小戒指','--candidates')['assets'][0]
        self.assertFalse(row['owners'])
        self.assertNotIn('version', row)
        self.assertFalse(self.get().active('@ring'))
        self.assertNotIn('sheet',self.get().bible['things']['ring'])
        self.assertRaises(ar.AssetError,self.get().hf_plan,'@ring',dict(scope=self.scope,has_more=False,items=[]))
        prev = [p.read_bytes() for p in self.files]
        (self.p/'rain.png').write_bytes(b'different')
        self.assertRaisesRegex(ar.AssetError,'changed',self.reg,'select','@ring','c02','--approve')
        self.assertRaises(ar.AssetError,self.reg,'select','@ring','c01','--approve','--owner','things.hat')
        self.assertEqual(prev, [p.read_bytes() for p in self.files])
        self.reg('reject','@ring','c02')
        self.assertRaises(ar.AssetError,self.reg,'select','@ring','c02','--approve')
        self.reg('select','@ring','c01','--approve')
        r = self.get()
        self.assertEqual(r.links['things.ring'],'@ring')
        self.assertEqual(r.active('@ring')['file'], 'refs/prop_ring_v1.png')
        self.assertEqual(r.quick(dict(props=dict(ring={})))[1],['@ring'])

    def test_intermediates_and_creature_inputs_are_not_attachments(self):
        b = self.get().bible
        b['people']['@keeper'] = dict(name='守门兽', design='盐晶鳞甲')
        write(self.files[1],b)
        owner = 'people.@keeper'
        tag = '@keeper'
        for stage, slot, f in [('sculpt',None,'a'),('face',None,'b'),('material','hide','gym'),
                               ('material','felt','rain')]:
            data = dict(owner=owner,stage=stage,source=f+'.png')
            if slot:
                data['slot']=slot
            cid = self.change(data)['results'][0]['id']
            self.assertRaises(ar.AssetError,self.reg,'select',tag,cid,'--approve')
            self.reg('select',tag,cid)
        self.assertFalse(self.get().active(tag))
        self.assertNotIn(owner,self.get().links)
        self.assertEqual(self.get().quick(dict(cast=[tag]))[1],[])
        inputs = ['c01','c02','c03','c04']
        self.assertEqual([r['id'] for r in self.get().candidates(tag) if r['status']=='selected'], inputs)
        self.change(dict(owner=owner,inputs=inputs,source='hat.png'))
        self.change(dict(owner=owner,stage='sculpt',source='snow.png'))
        self.reg('select',tag,'c06')
        self.assertRaisesRegex(ar.AssetError,'superseded input',self.reg,'select',tag,'c05','--approve')
        self.reg('select',tag,'c01')
        self.reg('select',tag,'c05','--approve')
        project=self.get()
        self.assertEqual(project.active(tag)['file'],'refs/char_keeper_image_v1.png')
        self.assertEqual(project.candidates(tag)[4]['inputs'],inputs)
        self.assertEqual(project.quick(dict(cast=[tag]))[1],[tag])
        self.assertNotIn('c01',json.dumps(project.snapshot([tag])))

    def test_shared_prop_split_only_on_approval(self):
        b = self.get().bible
        for key, sheet in [('clip','@a'),('ribbon','@hat'),('table','@gym')]:
            b['things'][key] = dict(name=key,sheet=sheet)
        write(self.files[1],b)
        for key, parent in [('clip','@a'),('ribbon','@hat'),('table','@gym')]:
            old = self.get().active(parent)
            change = dict(owner='things.'+key,source='rain.png')
            self.assertRaises(ar.AssetError,self.change,change)
            self.assertRaises(ar.AssetError,self.change,dict(change,tag='@'+key))
            self.assertRaises(ar.AssetError,self.change,dict(change,tag='@'+key,expected_sheet='@wrong'))
            self.change(dict(change,tag='@'+key,expected_sheet=parent))
            self.assertEqual(self.get().links['things.'+key],parent)
            self.reg('select','@'+key,'c01','--approve')
            r=self.get()
            self.assertEqual(r.links['things.'+key],'@'+key)
            self.assertEqual(r.active(parent),old)
            self.assertEqual(r.active('@'+key)['category'],'prop')
        self.assertEqual(self.get().links['things.hat'],'@hat')

    def test_legacy_pending_singletons_both_shapes(self):
        records = self.get().records
        old = dict(status='pending', file='rain.png', category='prop', display_name='帽子',
                   sha256=ar.digest(self.p/'rain.png'),version='v2')
        records['@hat']['candidate']=old
        records['@wet']=dict(old,category='character',display_name='雨中',version='v1')
        write(self.files[0],records)
        before = self.files[0].read_bytes()
        self.assertEqual(self.reg('show','@hat','--candidates')['assets'][0]['candidates'][0]['id'],'c01')
        self.assertEqual(self.files[0].read_bytes(),before)
        self.change(dict(tag='@hat',source='snow2.png'))
        self.assertEqual(len(self.get().candidates('@hat')),2)
        self.reg('select','@hat','c01','--approve')
        self.assertEqual(self.get().active('@hat')['version'],'v2')
        self.reg('select','@wet','c01','--owner','people.@a.states.wet','--approve')
        self.assertEqual(self.get().links['people.@a.states.wet'],'@wet')
        self.assertEqual(self.get().active('@wet')['version'],'v1')

    def test_pending_transaction_and_rebinding(self):
        before=[p.read_bytes() for p in self.files]
        change=dict(tag='@hat', source='snow2.png')
        for bad in [dict(stage='typo'),dict(stage='casting',status='approved',expected_version='v1'),
                    dict(expected_version='v7'),dict(inputs=['c07']),dict(owner='things.typo')]:
            self.assertRaises(ar.AssetError,self.change,[change,dict(change,**bad)])
        self.assertFalse((self.p/'refs/candidates/hat/c01.png').exists())
        self.assertEqual(before,[p.read_bytes() for p in self.files])
        self.upload(self.selected)
        self.sync(self.hf())
        self.sync(dict(platform='libtv',project_id='canvas-1',items=[
            dict(tag=self.selected,version='v1',node_id='n1')]))
        self.change(dict(tag=self.selected,source_id='new-img',source_type='image_job'))
        self.reg('select',self.selected,'c01','--approve')
        item=self.get().active(self.selected)
        self.assertTrue('libtv' not in item and 'asset' not in item)
        self.assertEqual(item['source_id'],'new-img')
        self.assertEqual(item['history'][0]['asset'],'element-1')
        self.assertEqual(item['history'][0]['libtv']['node_id'],'n1')

    def test_split_after_parent_changed_requires_review_again(self):
        b = self.get().bible
        b['things']['ribbon'] = dict(name='缎带',sheet='@hat')
        write(self.files[1], b)
        split = dict(owner='things.ribbon', tag='@ribbon', expected_sheet='@hat', source='rain.png')
        self.change(split)
        self.change(dict(tag='@hat',status='approved',source='snow2.png',expected_version='v1'))
        self.assertRaisesRegex(ar.AssetError,'older version',self.reg,'select','@ribbon','c01','--approve')
        self.assertEqual(self.get().links['things.ribbon'],'@hat')
        self.assertTrue(self.reg('show','@ribbon','--candidates')['assets'][0]['candidates'][0]['outdated'])
        self.assertEqual(self.change(split)['results'][0]['id'],'c02')
        self.reg('select','@ribbon','c02','--approve')
        self.assertEqual(self.get().links['things.ribbon'],'@ribbon')

    def test_first_picture_of_a_text_only_prop_invalidates_old_quick(self):
        b=self.get().bible
        b['things']['badge']=dict(name='徽章',design='铸铜校徽')
        write(self.files[1],b)
        self.d['props']={'badge':{'states':[['佩戴',0,9,'@a 胸前']]}}
        dest,receipt=self.quick()
        self.assertNotIn('@badge',receipt['reference_order'])
        self.change(dict(owner='things.badge',source='rain.png'))
        ar.guard_file(dest/'out',self.d['id'],dest/'spec.json')
        self.reg('select','@badge','c01','--approve')
        self.cli(SCENE/'g40.py','deliver',dest/'spec.json','--allow-stale',code=3)
        dest,receipt=self.quick('new')
        self.assertIn('@badge',receipt['reference_order'])
        ar.guard_file(dest/'out',self.d['id'],dest/'spec.json')

    def test_used_prop_stamp_and_legacy_coverage(self):
        bible = self.get().bible
        bible['things']['badge'] = dict(name='校徽',sheet='@hat',design='金属徽章')
        write(self.files[1],bible)
        spec=write(self.sc,dict(id='one',bible='../../bible.json',props={'hat':{}},beats=[dict(thing='hat')]))
        old=ar.spec_stamp(spec)
        whole=hashlib.md5(json.dumps(bible,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
        legacy=old.splitlines()[0]+'\n'+whole+'  ../../bible.json\n'
        self.assertEqual(ar.spec_stamp(spec,legacy),legacy)
        bible['things']['badge']['sheet']='@badge'
        write(self.files[1],bible)
        self.assertEqual(ar.spec_stamp(spec,old),old)
        self.assertNotEqual(ar.spec_stamp(spec,legacy),legacy)
        bible['things']['hat']['sheet']='@new'
        write(self.files[1],bible)
        self.assertNotEqual(ar.spec_stamp(spec,old),old)
        bible['things']['hat']['sheet']='@hat'
        bible['things']['badge']['design']='木制'
        write(self.files[1],bible)
        self.assertNotEqual(ar.spec_stamp(spec,old),old)

    def test_split_unused_sheet_does_not_break_delivery(self):
        b = self.get().bible
        b['things']['ribbon'] = dict(name='缎带',sheet='@hat')
        write(self.files[1], b)
        spec=write(self.sc,dict(id='clip',mode='pass',brief='@b 戴着围巾。',lang='zh',aspect='16:9',
                                  dur=5,bible='../../bible.json'))
        self.upload('@b')
        self.cli(SCENE/'g40.py','build',spec,'--fresh')
        self.change(dict(owner='things.ribbon',tag='@ribbon',expected_sheet='@hat',source='rain.png'))
        self.reg('select','@ribbon','c01','--approve')
        self.cli(SCENE/'g40.py','deliver',spec)
        self.cli(SCENE/'hf_request.py',spec,'--write',self.q/'params.json')
        b = self.get().bible
        b['things']['hat']['design']='改了创作设定'
        write(self.files[1],b)
        self.cli(SCENE/'g40.py','deliver',spec,code=3)
        self.cli(SCENE/'hf_request.py',spec,'--write',self.q/'stop.json',code=3)

    def test_prevent_swapped_roles_and_cross_project(self):
        r = self.get()
        self.assertRaises(ar.AssetError, r.quick,dict(people={'@a':{'sheet':'@b'}}))
        self.assertRaises(ar.AssetError, r.quick,dict(people={'@wrong':{'sheet':'@b'}}))
        self.assertRaises(ar.AssetError, r.quick,dict(people={'@a':{'name':'乙'}}))
        self.assertRaises(ar.AssetError, r.quick,dict(cast=['@a'],place='missing'))
        self.assertRaises(ar.AssetError, r.bind_text,self.d,{self.selected},'“@a”',[])
        self.assertRaises(ar.AssetError, self.reg, 'bind', '--higgsfield-root-id','root-2')
        other=self.tmp/'另一项目'
        other.mkdir()
        ar.main(['init',str(other)])
        write(self.sc,self.d)
        self.cli(DIRECT/'quick.py',self.src,self.sc,'--out',other/'wrong','--project',other,code=2)
        self.assertRaises(ar.AssetError, ar.guard_bundle, {},self.sc,other/'assets.json')
        self.assertFalse((other/'wrong').exists())

    def test_filenaming_batch_failures_inside_root(self):
        self.assertEqual(ar.filename('@char_ada_image_v1','character','v2','.jpg'),'refs/char_ada_image_v2.jpg')
        self.assertEqual(ar.filename('@room','environment','v3','.PNG'),'refs/loc_room_v3.png')
        self.assertEqual(ar.filename('@hat','prop','v1','.webp'),'refs/prop_hat_v1.webp')
        self.assertEqual(ar.filename('@ada','character','v1','.mp4'),'refs/char_ada_video_v1.mp4')
        before=[p.read_bytes() for p in self.files]
        (self.p/'outside').symlink_to(self.tmp)
        for key in ('../a.png', '/tmp/out', 'outside/a.png'):
            self.assertRaises(ar.AssetError,self.get().path,key)
        bad=dict(tag='@other', category='prop', source='rain.png',status='approved')
        for patch_ in ({'tag':'@B'}, {'version':'v0'}, {'owner':'people.@a'}, {'tag':'@../x'}):
            self.assertRaises(ar.AssetError,self.change,[dict(bad,tag='@new'),dict(bad,**patch_)])
        self.assertEqual(before,[p.read_bytes() for p in self.files])
        self.assertFalse((self.p/'refs/prop_new_v1.png').exists())
        with patch.object(ar,'atomic',side_effect=OSError('out of space')):
            self.assertRaises(OSError,self.change,bad)
        self.assertEqual(before,[p.read_bytes() for p in self.files])

    def test_changed_file_rejected(self):
        self.pass_clip()
        (self.p/'refs/char_a_snow_image_v1.png').write_bytes(b'different')
        self.assertRaises(ar.AssetError,self.get().snapshot,[self.selected])
        self.assertRaises(ar.AssetError,self.update)
        self.cli(SCENE/'g40.py','deliver',self.sc,'--allow-stale',code=3)
        self.cli(SCENE/'hf_request.py',self.sc,'--allow-stale',code=3)

    def test_duplicate_keys_and_linked_project(self):
        (self.p/'assets.json').write_text('{"@a": {}, "@a": {}}')
        self.assertRaises(ar.AssetError,self.get)
        child=self.tmp/'links'
        child.mkdir()
        (child/'bible.json').symlink_to(self.p/'bible.json')
        self.assertRaises(ar.AssetError,ar.main,['init',str(child)])

    def upload(self, tag):
        rec=self.get().active(tag)
        self.sync(dict(platform='upload',tag=tag,version=rec['version'],sha256=rec['sha256'],
                       media=tag[1:]+'-id',kind='image'))

    def hf(self, **changes):
        row=dict(id='element-1',name='a_snow',version='v1',category='character',status='completed',
                 asset_id='group-1', medias=[dict(id='a_snow-id',type='media_input')])
        return dict(scope=self.scope,items=[dict(row,**changes)])

    def test_project_scope_lookup_and_backend_handle(self):
        self.upload(self.selected)
        lib=dict(scope=self.scope, has_more=False, items=[])
        r=self.get()
        for bad in ({'scope':dict(kind='personal')},{'scope':dict(kind='project',project_root_id='B')},
                    {'has_more':True},{'error':'timeout'}):
            self.assertRaises(ar.AssetError,r.hf_plan,self.selected,dict(lib,**bad))
        args=r.hf_plan(self.selected,lib)['args']
        self.assertEqual(args['scope'],self.scope)
        self.assertNotIn('name',args)
        self.assertNotIn('element_folder',args)
        self.assertEqual(r.hf_plan(self.selected,lib,self.selected)['args']['name'],self.selected)
        self.assertRaises(ar.AssetError,self.sync,dict(self.hf(),scope=dict(kind='personal')))
        reply=self.hf(name='snow_look')
        self.assertFalse(self.sync(reply,'--tag',self.selected)['conflicts'])
        item=self.get().active(self.selected)
        self.assertEqual((item['asset'],item['higgsfield_name']),('element-1','snow_look'))
        self.assertEqual(self.get().hf_plan(self.selected,dict(lib,items=reply['items']))['operation'],'elements_get')
        self.assertRaises(ar.AssetError,self.get().hf_plan,self.selected,lib)
        self.update()
        self.assertNotIn('asset',self.get().active(self.selected))
        self.assertRaises(ar.AssetError,self.get().hf_plan,self.selected,lib)

    def test_only_one_binding_media_or_element_and_order(self):
        self.upload(self.selected)
        self.upload('@gym')
        self.assertFalse(self.sync(self.hf())['conflicts'])
        self.pass_clip()
        self.cli(SCENE/'g40.py','deliver',self.sc)
        dest=self.q/'params.json'
        self.cli(SCENE/'hf_request.py',self.sc,'--write',dest)
        params=ar.read(dest)
        self.assertEqual(params['medias'],[dict(role='image_references',value='gym-id')])
        self.assertIn('<<<element-1>>>',params['prompt'])
        self.assertIn('@Image1',params['prompt'])
        self.assertNotIn('group-1',params['prompt'])
        path=self.q/'out/clip.refs.txt'
        path.write_text('1  @gym   place\n2  @a_snow   identity\n')
        self.cli(SCENE/'hf_request.py',self.sc,'--allow-stale',code=3)
        self.cli(SCENE/'g40.py','deliver',self.sc,'--allow-stale',code=3)

    def test_drift_and_offline_guards(self):
        self.upload(self.selected)
        self.assertTrue(self.sync(self.hf(version='v2'))['conflicts'])
        self.assertEqual(self.get().active(self.selected)['version'],'v1')
        self.pass_clip('@a_snow 在窗边。')
        self.cli(SCENE/'hf_request.py',self.sc,'--allow-stale',code=3)
        self.sync(self.hf())
        reg=self.get()
        reg.meta['offline']=True
        reg.save({})
        self.pass_clip('@a_snow 在窗边。')
        msg=self.cli(SCENE/'hf_request.py',self.sc,'--write',self.q/'forbidden',code=3)
        self.assertIn('offline',msg)
        self.assertFalse((self.q/'forbidden').exists())

    def test_libtv_project_binding_survives_in_history_only(self):
        item=dict(tag=self.selected,version='v1',node_id='n1',asset_id='a1')
        reply=dict(platform='libtv',project_id='canvas-1',items=[item])
        self.assertRaises(ar.AssetError,self.sync,dict(reply,project_id='other'))
        self.assertRaises(ar.AssetError,self.sync,dict(reply,items=[dict(item,version='v4')]))
        self.sync(reply)
        self.pass_clip('@a_snow 在灯下。')
        settings=self.q/'out/clip.settings.json'
        self.assertEqual(self.reg('libtv-refs',settings)['nodes'],{self.selected:'n1'})
        self.update()
        self.assertRaises(ar.AssetError,self.reg,'libtv-refs',settings)
        r=self.get().active(self.selected)
        self.assertNotIn('libtv',r)
        self.assertEqual(r['history'][0]['libtv']['asset_id'],'a1')

    def test_text_group_uses_words_without_inventing_a_picture(self):
        bible=ar.read(self.p/'bible.json')
        bible['people']['@crowd']=dict(kind='group',name='穿蓝衣的观众',anchor='三位穿蓝衣的观众。')
        write(self.p/'bible.json',bible)
        r=self.get()
        self.assertIn('@crowd',r.lookup(['@crowd'])['text_only'])
        doc,tags=r.quick(dict(cast=['@crowd'],extras=['@a'],costume={'@a':'snow'}))
        self.assertEqual(doc['people']['@crowd']['design'],'三位穿蓝衣的观众。')
        self.assertEqual(tags,[self.selected])
        body='穿蓝衣的 @crowd 看向 @a 和 @a_extra 。'
        text,blocks=r.bind_text(doc,tags,body,[('SHOTS',body)])
        self.assertEqual(text,'穿蓝衣的观众 看向 @a_snow 和 @a_extra 。')
        self.assertEqual(text,dict(blocks)['SHOTS'])

    def test_real_order_changes_detected(self):
        r=self.get()
        order=['@b',self.selected,'@gym']
        snap=r.snapshot(order)
        self.assertRaises(ar.AssetError,r.verify,snap,list(reversed(order)))
        self.assertRaises(ar.AssetError,r.verify,snap,order+['@b'])
        self.assertRaises(ar.AssetError,r.verify,snap,order[:-1])

    def test_source_hash_before_receipt_and_platform_identity(self):
        self.assertRaises(ar.AssetError,self.sync,dict(platform='upload',tag=self.selected,version='v1',
                          sha256='wrong',media='m',kind='image'))
        self.upload(self.selected)
        self.assertTrue(self.sync(self.hf(medias=[dict(id='wrong',type='media_input')]))['conflicts'])
        self.assertNotIn('asset',self.get().active(self.selected))
        self.assertFalse(self.sync(self.hf())['conflicts'])
        self.assertTrue(self.sync(self.hf(id='foreign'))['conflicts'])
        self.assertEqual(self.get().active(self.selected)['asset'],'element-1')

    def test_film_build_uses_shared_project(self):
        spec=talk()
        spec.pop('quick',None)
        spec.pop('people')
        spec.update(place='gym',cast=['@a','@b'],costume={'@a':'snow'})
        write(self.p/'ring.json',spec)
        self.cli(SCENE/'g40.py','film','build',self.p)
        row=ar.read(self.p/'out/ring.settings.json')
        self.assertEqual(row['references'],['@b',self.selected,'@gym'])
        self.get().verify(row['asset_snapshot'],row['references'])

    def test_legacy_import_and_standalone_boundary(self):
        legacy=self.tmp/'legacy'
        write(legacy/'bible.json',dict(people={'@old':{'sheet':'@old'}}))
        write(legacy/'elements.json',[dict(name='old',category='character',version='v4',
              tag='@char_old_image_v4',element_id='id-1')])
        self.assertIsNone(ar.locate(legacy))
        ar.main(['init',str(legacy),'--import-elements','--offline'])
        r=ar.locate(legacy)
        self.assertTrue(r.active('@old')['conflict'])
        self.assertEqual(r.active('@old')['version'],'v4')
        self.assertRaises(ar.AssetError,ar.main,['init',str(legacy),'--import-elements'])
        self.assertRaises(ar.AssetError,r.scope)
        (legacy/'ref.png').write_bytes(b'old')
        link=write(legacy/'change.json',dict(tag='@old',expected_version='v4',version='v4',
                                          status='approved',file='ref.png'))
        ar.main(['register',str(legacy),str(link)])
        linked=ar.locate(legacy).active('@old')
        self.assertEqual(linked['file'],'ref.png')
        self.assertEqual(linked['asset'],'id-1')
        self.assertTrue(linked['conflict'])
        write(self.q/'bible.json',{})
        self.assertIsNone(ar.locate(self.q))


if __name__ == '__main__':
    unittest.main()
