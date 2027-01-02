"""Compile a companion angle from an approved CineDance place. Never overwrites the plan."""
import json
import math
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from plate_art import line, sentence, visible


def relative(azimuth, facing):
    angle=(float(azimuth)-float(facing)+180)%360-180
    if not math.isfinite(angle):
        raise ValueError('facing and light azimuth must be finite')
    if abs(angle) < 5:
        return 'ahead on the viewing axis'
    if abs(angle)>175:
        return 'behind the viewpoint'
    return ('on the right' if angle>0 else 'on the left')+(' behind the viewpoint' if abs(angle)>90 else ' of the view')


def direction(mark, setup):
    if 'at' in mark:
        x,y=mark['at']
    elif 'box' in mark:
        (x0,y0),(x1,y1)=mark['box']
        x,y=(x0+x1)/2,(y0+y1)/2
    else:
        raise ValueError('Choose point or box landmarks. Describe walls separately.')
    u,v=setup['at']
    if math.hypot(x-u,y-v)<0.01:
        raise ValueError('Point falls on the camera')
    angle=math.atan2(x-u,y-v)-math.radians(float(setup['facing']))
    if math.cos(angle)<=0:
        raise ValueError('Landmark behind the view: select only visible marks or choose another setup')
    offset=math.sin(angle)
    return 'near the centre' if abs(offset)<.10 else ('to the right' if offset>0 else 'to the left')


def build(place, shot):
    if not isinstance(place,dict) or not isinstance(shot,dict):
        raise ValueError('expected place and view objects')
    if shot.get('approved_master') is not True or not place.get('card'):
        raise ValueError('Use a confirmed location master as reference one')
    setup=place['setups'][shot['setup']]
    key=place['light']['key']
    rel='overhead' if key.get('el')=='overhead' else relative(key['az'],setup['facing'])
    if 'hour' in shot and shot['hour']!=place['hour']:
        raise ValueError('Edit the hour as a separate state first')
    if set(shot)-{'approved_master','setup','hour','frame','marks','people','details','optical_note','occlusion'}:
        raise ValueError('No new geometry or lighting overrides on companion views')
    marks=shot['marks']
    if not isinstance(marks,list) or not marks:
        raise ValueError('Name one or more visible landmarks')
    def words(d,k):
        return line(d[k],k)
    def position(item):
        return words(item,'en')+' '+direction(item,setup)
    anchors=[position(place['plan']['marks'][m]) for m in marks]
    details,notes=visible({'art':{'details':shot.get('details',[])}})
    paragraphs=[sentence(words(shot,'frame')+', '+words(setup,'en')+', '+words(place,'hour')),
                'Keep the frame free of captions, interface graphics, borders and watermarks.']
    people=shot.get('people',[])
    if not isinstance(people,list):
        raise ValueError('people must be a list')
    if people:
        blocks=[]
        for i,actor in enumerate(people,2):
            spot=place['plan']['spots'][actor['spot']]
            blocks.append('Reference %d supplies only the identity and clothing of %s, %s. %s %s %s' %
                          (i,words(actor,'handle'),position(spot),sentence(words(actor,'action')),
                           sentence(words(actor,'contact')),sentence(words(actor,'light_response'))))
        paragraphs.append(' '.join(blocks))
    world='Reference one fixes the layout, surface wear, weather and placement of all objects. '+'. '.join(sentence(a).rstrip('.') for a in anchors)+'.'
    if not people:
        world+=' The space stays empty.'
    if shot.get('occlusion'):
        world+=' '+sentence(words(shot,'occlusion'))
    paragraphs.append(' '.join([world]+[sentence(d) for d in details]))
    paragraphs.append('The same source, '+words(key,'what')+', is '+rel+
                      ' for this angle. Preserve '+words(key,'lands')+
                      '. Air separates the near forms from the more distant surfaces with a gradual loss of contrast.')
    paragraphs.append('Match the first reference for lens character, colour, highlights, shadow texture and grain.'+
                      (' '+sentence(words(shot,'optical_note')) if 'optical_note' in shot else ''))
    return '\n\n'.join(paragraphs), notes


if __name__=='__main__':
    if len(sys.argv)!=3:
        sys.exit('usage: coverage.py place.json view.json')
    try:
        result,notes=build(*(json.loads(Path(p).read_text(encoding='utf-8')) for p in sys.argv[1:]))
        for note in notes:
            print(note,file=sys.stderr)
        print(result)
    except (ValueError, KeyError, TypeError, OSError, AttributeError, IndexError) as e:
        sys.exit('Check the place and view: '+str(e))
