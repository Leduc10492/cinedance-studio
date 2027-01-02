"""Artwork, physical continuity and derived view checks. No renders."""
from pathlib import Path
import copy
import json
import re
import runpy
import unittest

ROOT=Path(__file__).resolve().parents[1]
mod=runpy.run_path(str(ROOT/'scripts/card_build.py'))
build,lint=mod['build'],mod['card_lint'].lint
views=runpy.run_path(str(ROOT/'scripts/coverage.py'))
read=lambda name:(ROOT/'references'/name).read_text(encoding='utf-8')
specs={x['id']:x for x in json.loads(read('specs.json'))}
art,shot=[json.loads(m) for m in re.findall(r'~~~json\n(.*?)\n~~~',read('art-direction.md'),re.S)]
k=specs['back_kitchen_dawn']
place=json.loads(read('plan_example.json'))


class TestArt(unittest.TestCase):
    def test_kitchen(self):
        x=build(dict(k,art=art))
        self.assertEqual(lint(x,'seedream')[1],[])
        for part in ['polished steel','broad dull reflection','pale arc','single rectangle',
                     'High local contrast','lifted blacks','rolling off softly','crosses the lunchbox']:
            self.assertIn(part,x)
        for part in ['hairline scratch','soft and matte','clips to pure white','small and round','every edge stays soft']:
            self.assertNotIn(part,x)
        self.assertEqual(len(x.strip().split('\n\n')),7)
        self.assertTrue(lint(x.replace('High local contrast','Every texture stays soft and matte'),'seedream')[1])

    def test_film_close_on_a_modern_card(self):
        parts=build(dict(k,art=art)).strip().split('\n\n')
        parts[5]='Vintage anamorphic lens. Highlights rolling off softly, never clipping. Low macro contrast and high micro contrast. A photographed location, no CGI, no game-engine look, no digital cleanliness, no oversharpening.'
        self.assertEqual(lint('\n\n'.join(parts),'seedream')[1],[])
        parts[2]+=' No other door.'
        self.assertTrue(any('negative words' in f for f in lint('\n\n'.join(parts),'seedream')[1]))

    def test_resolution(self):
        for key in ('distance_ok','motion_ok','light_ok'):
            d=dict(art['details'][0],**{key:False})
            self.assertNotIn('pale arc',build(dict(k,art={'details':[d]})))
        x=build(dict(k,traces=['a tiny hairline scratch less than a millimetre wide cuts through the dark far door at floor level']))
        self.assertNotIn('hairline scratch',x)

    def test_old_and_new_share_space(self):
        for spec in specs.values():
            old=build(dict(spec,finish='legacy'))
            new=build(spec)
            self.assertEqual(lint(new,'seedream')[1],[],spec['id'])
            self.assertEqual(lint(old,'seedream')[1],[],spec['id'])
            self.assertIn('soft and matte',old)
            for landmark in spec['landmarks']:
                self.assertIn(landmark,new)
            self.assertNotIn('soft and matte',new)
        passage=specs['steamer_passage_night']
        self.assertEqual(mod['plan'](passage),mod['plan'](dict(passage,art={'lens':'neutral'})))

    def test_night_and_glass(self):
        street=specs['crossroads_night']
        self.assertIn('local pools of exposure',build(street))
        self.assertIn('only the visible source',build(dict(street,art={'night':'open'})))
        self.assertNotIn('At night',build(k))
        for register in ('editorial','action','empty','performance','narrative'):
            card=build(dict(k,art={'register':register}))
            self.assertIn('spherical' if register=='editorial' else 'anamorphic',card)
            self.assertEqual(lint(card,'seedream')[1],[])
        neutral=build(dict(k,art={'lens':'neutral','grain':'clean'}))
        self.assertNotIn('anamorphic',neutral)
        self.assertNotIn('grain',neutral)

    def test_malformed(self):
        for a in [{'accents':[{'colour':'red'}]}, {'planes':['door','door','sink']},
                  {'materials':[{'surface':'iron'}]}, {'details':[{'text':'scratch'}]},
                  {'register':'typo'}, {'night':'open'}, {'light':'extra'}]:
            with self.assertRaises(ValueError):
                build(dict(k,art=a))
        with self.assertRaises(ValueError):
            build(dict(k,finish='legacy',art=art))

    def test_coverage(self):
        before=copy.deepcopy(place)
        occupied=views['build'](place,shot)[0]
        self.assertIn('on the left',occupied)
        self.assertIn('Reference 2',occupied)
        self.assertIn('Her weight',occupied)
        self.assertNotIn('space stays empty',occupied)
        empty=views['build'](place,dict(shot,people=[]))[0]
        self.assertIn('space stays empty',empty)
        self.assertNotIn('apron',empty)
        self.assertEqual(place,before)
        self.assertIn('right',views['relative'](45,0))
        self.assertIn('left',views['relative'](45,180))
        self.assertIn('ahead',views['relative'](45,45))

    def test_coverage_rejects(self):
        for change in ({'approved_master':False},{'hour':'night'},{'light':{}},{'marks':[]},
                       {'setup':'A','marks':['sink'],'people':[{'spot':'unknown'}]}):
            with self.assertRaises((ValueError,KeyError)):
                views['build'](place,dict(shot,**change))
        with self.assertRaises(ValueError):
            views['direction']({'at':[0,-2]},place['setups']['A'])


if __name__=='__main__':
    unittest.main()
