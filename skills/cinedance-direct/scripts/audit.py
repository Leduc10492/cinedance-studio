"""Read-only review of selected native Quick results, including older 1.8.1 receipts."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from routing import story_in_request

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'cinedance-scene/scripts'))
import photography


def norm(value):
    return re.sub(r'[\s。.!！?？,，;；]+', '', value) if isinstance(value, str) else ''


def field_checks(d):
    """Heuristics for review only. A deliberate repeated image may be correct."""
    tr = d.get('treatment') or {}
    shots = d['beats']
    if norm(d.get('direction')) and any(norm(d['direction']) == norm(b.get('composition')) for b in shots):
        yield 'CD-DIRECTION direction duplicates composition; describe interaction or circumstances'
    if norm(tr.get('key_image')) and norm(tr['key_image']) == norm(shots[-1].get('composition')):
        yield 'CD-KEY-IMAGE key_image duplicates final composition; check visible outcome'
    site = norm(d['place'].get('map'))
    if any(norm(v) and norm(v) in site for v in (tr.get('subtext'), d.get('direction'))):
        yield 'CD-MAP place.map contains performance text; check landmarks and paths'
    lights = [norm(beat.get('light')) for beat in shots if beat.get('light')]
    if len(lights) > len(set(lights)):
        yield 'CD-LIGHT-REPEAT repeated shot lighting; check exposure and material from each viewpoint'
    seen = set()
    for actor, record in d.get('acting', {}).get('people', {}).items():
        against = record.get('task', {}).get('against')
        value = norm(against.get('zh') if isinstance(against, dict) else against[1] if against else '')
        if value and (value in seen or value == norm(tr.get('stakes'))):
            yield 'CD-AGAINST ' + actor + ' shares an obstacle with stakes or another role; check individual tasks'
        seen.add(value)
    refs = d.get('refs') or []
    if refs and all(r.get('role') == 'look' for r in refs) and not d['place'].get('card') and not d.get('things'):
        yield 'CD-REF-ROLE all references are look; verify scene, prop, character and audio bindings'


def audit(roots, *, expect_workflow=None, expect_story=None):
    groups = defaultdict(list)
    results = []
    for root in roots:
        data = json.loads((root / 'receipt.json').read_text(encoding='utf-8'))
        doc = json.loads((root / 'spec.json').read_text(encoding='utf-8'))
        request = (root / 'request.txt').read_text(encoding='utf-8')
        name = doc['id']
        opening = data['opening']
        checks = list(data['checks'])
        checks.extend(field_checks(doc))
        if expect_workflow and data['workflow'] != expect_workflow:
            checks.append('CD-WORKFLOW expected ' + expect_workflow)
        if expect_story and opening['story'] != expect_story:
            checks.append('CD-STORY-MODE expected ' + expect_story)
        for key in ('request.txt', 'spec.json', 'prompt.txt'):
            if sha256((root / key).read_bytes()).hexdigest() != data['files'].get(key):
                checks.append('CD-DRIFT ' + key)
        opts = doc.get('delivery') or {}
        if opening.get('style') == 'verbatim' and opts.get('style_verbatim') is not True:
            checks.append('CD-STYLE-ORIGIN style_source was treated as a lock without explicit style_verbatim')
        try:
            photography.check(doc, doc.get('style_prefix'), doc['place'], quick=True)
        except ValueError as exc:
            checks.append('CD-PHOTOGRAPHY ' + str(exc).removeprefix('CD-PHOTOGRAPHY '))
        if opening['story'] == 'verbatim':
            opts = doc['delivery']
            if opts.get('story_source') == 'request.txt':
                if not story_in_request(request, opts['story_verbatim']):
                    checks.append('CD-STORY-ORIGIN unmarked request text')
            elif not opening.get('sources', {}).get('story'):
                checks.append('CD-STORY-ORIGIN external source has no evidence')
        if data['workflow'] == 'compiler' and any(not row.get('source') for row in data['shots']):
            checks.append('CD-SOURCE missing shot source')
        for key in ('mood', 'look'):
            value = norm((doc.get('treatment') or {}).get(key))
            if value:
                groups[key, value].append(name)
        results.append(dict(id=name, workflow=data['workflow'], story=opening['story'], style=opening.get('style'),
                            checks=list(dict.fromkeys(checks)),
                            review={s['n']:s['review'] for s in data['shots'] if s.get('review')}))
    return dict(results=results, repeated=[dict(field=key, ids=ids) for (key,_),ids in groups.items() if len(ids)>1])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('results', type=Path, nargs='+', help='selected directories containing receipt.json')
    parser.add_argument('--expect-workflow', choices=('direct', 'compiler'))
    parser.add_argument('--expect-story', choices=('authored', 'verbatim', 'omitted'))
    args = parser.parse_args()
    report = audit(args.results, expect_workflow=args.expect_workflow, expect_story=args.expect_story)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if any(check.split()[0] in {'CD-DRIFT', 'CD-WORKFLOW', 'CD-STORY-MODE', 'CD-SOURCE', 'CD-STORY-ORIGIN', 'CD-PHOTOGRAPHY', 'CD-STYLE-ORIGIN'}
           for row in report['results'] for check in row['checks']):
        sys.exit(1)
