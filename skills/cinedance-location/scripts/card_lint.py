"""Preflight for a location-card image prompt (SKILL.md). Standard library only.

usage: python3 scripts/card_lint.py [--model seedream|soul] FILE...
           one line per file: OK, or FAIL with what is missing; exit 1 on any FAIL. A card has no word minimum or maximum. With
           --model soul, warnings (never a FAIL) say when a card belongs on Seedream: over about 600 words, a street or
           shopfront, a small room, a vehicle, another world.
       python3 scripts/card_lint.py --edit [--allow-light] FILE...
           the same for an EDIT prompt that makes a second state of a card from the card itself; several edit prompts
           in one file are separated by a line of "---". One change per edit ("Change only the hour and the weather"
           fails); no camera or lens word; a new light source (a lamp, lightning, daylight) fails unless "Change only
           the hour" or --allow-light. Over about 120 words it warns (never a FAIL).

Check map and photographic treatment separately. The existing matte profile is limited to legacy cards."""
import json
import os
import re
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plate_art

FILM = '35mm colour negative motion-picture film'
SOUL_WORDS = 600
# the tonal key: "low-key", or on a day card this sentence (soft, low in contrast, the sun raking from the side)
DAY_TONE = 'a soft, low-contrast frame inside the sunlit and the shaded areas, the highlights rolling off gently'
# a bold designed palette (stylised places) keeps the same softness: card_build.py writes this sentence
DESIGNED_PALETTE = 'the palette is bold and designed, each colour laid in broad, soft, matte fields'
# production words that pull the image model toward game art and renders; a card speaks only film and stills photography
# "sheets", "panels", "level" and "blender" are production words only in these senses: dust sheets, a control panel, the
# lower level and a kitchen blender are things in the place
SHEETS = (r'(?:reference|model|character|location|sprite|turnaround|design|concept|style|asset|prop|costume|expression|pose|'
          r'layout)[- ]sheets?|sheets? of (?:a|an|the|this|that|one|its|our|my)')
PANELS = (r'in (?:one|a single|two|three|four|five|six|several|separate|multiple|each|its own) panels?|'
          r'(?:multi|split|comic|storyboard)[- ]panels?|panels?[- ](?:layout|grid)')
LEVELS = r'level[- ]design|(?:game|video[- ]?game|bonus|boss|tutorial)[- ]levels?|levels? (?:select|editor|map)|level horizons?'
BLENDER = r'(?:in|with|using|from) blender|blender[- ](?:renders?|scenes?|cycles|eevee|3-?d|models?)'
PRODUCTION = re.compile(r'\b(location[- ]cards?|reference[- ](?:cards?|sheets?|images?)|references?|' + SHEETS +
                        r'|turnarounds?|' + PANELS + r'|assets?|concept[- ]art|'
                        r'environment[- ](?:design|art)|' + LEVELS + r'|video[- ]?games?|games?|gaming|gameplay|'
                        r'3-?d|render(?:s|ed|ing|er)?|cgi|cg|matte[- ]painting|digital[- ](?:art|painting)|illustration|'
                        r'unreal|octane|' + BLENDER + r'|keyshot)\b', re.I)
# a small room: the corner view written as the picture (SKILL.md, Rooms)
# "flat", "office" and "cell" alone are not rooms ("a flat salt pan", "a post office"); "a flat's kitchen", "an office room" are
# a room word in front of a building, garden, wing or window names that, not the room ("an apartment block's courtyard",
# "a kitchen garden", "the stairwell of an apartment block")
ROOM = re.compile(r'\b(kitchen|kitchenette|bedroom|bathroom|living room|sitting room|dining room|front room|back room|bedsit|'
                  r'apartment|study|parlour|classroom|hotel room|room|attic)\b'
                  r'(?![- ](?:blocks?|buildings?|complex(?:es)?|towers?|houses?|gardens?|wings?|windows?|centres?|centers?|'
                  r'doors?|stairs?|stairwells?|staircases?|courtyards?|yards?|landings?|lobby|lobbies|corridors?|entrances?|'
                  r'balcon(?:y|ies)|roofs?|rooftops?|terraces?|porch(?:es)?)\b)')
# "saloon" alone is a lounge (a ship's or an airship's saloon), never a car: a saloon car is a car
VEHICLE = re.compile(r'\b(car|cab|cockpit|truck|van|bus|trolleybus|minibus|taxi|lorry|aircraft|airliner|plane|aeroplane|'
                     r'airplane|jet|jetliner|train carriage|carriage|train|tram|streetcar|coach|campervan|camper|motorhome|rv|'
                     r'caravan|limousine|limo|ambulance)\b')
# places for cars, not the inside of one
NOT_VEHICLE = re.compile(r'\b(?:car[- ]parks?|(?:car[- ])?parking(?:[- ](?:lots?|garages?|decks?|spaces?|bays?))?|'
                         r'garage forecourts?|(?:train|bus|coach|tram|metro|subway|railway)[- ](?:stations?|stops?|depots?|'
                         r'shelters?|terminals?|platforms?|yards?))\b')
BACK_WALL = re.compile(r'\b(?:back|far|rear) wall\b')
# the opening of a hall card (card_build.py, kind hall)
HALL_FORM = 'looking diagonally across the hall into its far corner'
# a place that is itself enclosed (a cave, a crypt, a tunnel: the head of the place after "a real") keeps the back-wall rule
ENCLOSED = re.compile(r"\breal,?(?: untouched)? (?:[\w'’-]+ ){0,3}?(?:caves?|caverns?|grott(?:o|os|oes)|crypts?|vaults?|bunkers?|"
                      r"mines?|tunnels?)\b")
PASSAGE = re.compile(r'\bview down the length of\b')
HULL = re.compile(r'\b(hulls?|fuselages?|airships?|zeppelins?|dirigibles?|gondolas?|ships?|boats?|submarines?|keels?|'
                  r'aircraft|airliners?|planes?|carriages?|trains?|trams?|buses|bus|coaches|coach|liners?|steamers?|'
                  r'ferr(?:y|ies)|yachts?|vessels?|spacecraft|capsules?)\b')
OTHER_WORLD = re.compile(r'\b(another planet|other planet|alien|otherworldly|other world|another world)\b')
# an invented earthly place is written as a real place in its own region and era
INVENTED = re.compile(r'\b(fictional|fictitious|imaginary|invented|fantasy|fairy[- ]tale|make-believe|made-up)\b')
STREET = re.compile(r'\b(street|shopfront|shop|fascia|caf\u00e9|cafe|laundrette|crossroads|junction|storefront|high street)\b')
GLOW_EYES = re.compile(r'\bglow\w*\s+eyes?\b|\beyes?\s+(?:that\s+)?glow')
SYMM = re.compile(r'\b(symmetrical|symmetric|symmetry|one-point perspective|square-on|straight-on|frontal view|'
                  r'head-on|centred vanishing|centered vanishing|dead centre|dead center)\b')
LETTERS = re.compile(r'\b(lettering|letters|lettered|inscriptions?|logos?|wordmarks?|'
                     r'writing(?![- ](?:desks?|tables?|slopes?|bureaus?|bureaux|cases?|box(?:es)?|rooms?|cabinets?|chairs?|paper))|'
                     r'written|printed words|text|'
                     r'numerals?|digits|captions?|labels?|signage|posters?)\b'
                     r'|\b(?:read(?:s|ing)?|say(?:s|ing)?|spell(?:s|ing)?)\s+["“\'‘]'
                     r'|["“][A-Z][A-Z0-9 \'-]{2,}["”]|\b[A-Z]{4,}\b')
CLOSE = re.compile(r'\b(close-up|closeup|close up|detail shot|macro|insert shot|'
                   r'aerial(?=[- ](?:views?|shots?|photo\w*|perspectives?|angles?|images?|footage|pictures?|vantage))|'
                   r'top-down|bird\'s-eye|overhead view|'
                   r'isometric|fisheye|cutaway)\b')
# people named by their job: a bartender in a slot draws one
JOBS = (r'bartenders?|barm[ae]n|barmaids?|waiters?|waitress(?:es)?|chefs?|cashiers?|clerks?|receptionists?|concierges?|'
        r'bellboys?|bellhops?|doorm[ae]n|janitors?|nurses?|doctors?|surgeons?|patients?|priests?|monks?|nuns?|soldiers?|'
        r'police(?:m[ae]n|wom[ae]n)?|officers?|sailors?|fisherm[ae]n|farmers?|shopkeepers?|vendors?|stallholders?|'
        r'dancers?|musicians?|djs?|pilots?|captains?|inmates?|prisoners?|guests?|tourists?|shoppers?|attendants?|'
        r'stewards?|stewardess(?:es)?|crew')
# a seat, door, side or vehicle named after its user is a thing ("the driver's seat", "the passenger lift", "the captain's
# chair", "a DJ booth", "the workers' lockers"), not a person
# "passenger" in front of a place or vehicle noun ("a passenger airship", "the passenger lounge") is a thing too
SEAT = re.compile(r"\b(?:driver|passenger|customer|visitor|guard|worker|traveller|traveler|resident|" + JOBS + r")"
                  r"(?:['’]s|s['’]|s)?\s+(?:seats?|chairs?|benches|bench|stools?|doors?|sides?|windows?|footwells?|cabins?|"
                  r"compartments?|entrances?|rails?|booths?|counters?|desks?|carts?|trolleys?|stands?|stations?|stage|"
                  r"lodges?|offices?|quarters|mess|lockers?|lifts?|elevators?|cabs?|jets?|planes?|aircraft|airliners?|"
                  r"trains?|carriages?|coaches|coach|bus(?:es)?|ferry|ferries|ships?|decks?|terminals?|lounges?|halls?|"
                  r"rooms?|houses?|huts?|markets?|shops?|areas?|gates?|platforms?|steps|stairs?|tables?|beds?|bunks?|"
                  r"lights?|uniforms?|caps?|coats?|jackets?|aprons?|bags?|cars?|vans?|boats?|nets?|corridors?|walkways?|"
                  r"crossings?|toilets?|sheds?|stalls?|wards?|airships?|zeppelins?|dirigibles?|liners?|steamers?|vessels?|"
                  r"gondolas?|saloons?|galleys?|gangways?|concourses?|wings?|accommodation|flights?|tickets?|luggage|baggage|"
                  r"passages?|passageways?|catwalks?|aisles?|hatch(?:es)?|ladders?|mess(?:es)?|hallways?)\b", re.I)
PEOPLE = re.compile(r'\b(people|persons?|man|men|woman|women|figures?|crowds?|workers?|child(?:ren)?|boys?|girls?|guards?|'
                    r'customers?|passengers?|drivers?|someone|somebody|occupants?|visitors?|travell?ers?|residents?|'
                    r'actors?|characters?|' + JOBS + r')\b')
# an animal in the description invites one in; a statue, a toy, a thing or a place named after one does not ("a rocking
# horse", "the fish crates", "a bird cage", "the fish warehouses", "the horse stables")
ANIMALS = re.compile(r'(?<!rocking )(?<!toy )(?<!wooden )(?<!china )(?<!stuffed )(?<!carved )(?<!stone )(?<!bronze )'
                     r'(?<!clothes )(?<!vaulting )\b(cats?|kittens?|dogs?|pupp(?:y|ies)|horses?|ponies|pony|cows?|cattle|'
                     r'sheep|goats?|pigs?|chickens?|hens?|roosters?|birds?|gulls?|seagulls?|pigeons?|crows?|ravens?|owls?|'
                     r'ducks?|geese|swans?|parrots?|fish(?:es)?|rats?|mice|insects?|moths?|butterfl(?:y|ies)|bees?|wasps?|'
                     r'deer|wol(?:f|ves)|fox(?:es)?|snakes?|spiders?|lizards?|monkeys?|rabbits?|squirrels?|animals?|'
                     r'wildlife|livestock|poultry)\b'
                     r'(?!(?:[\'’]s|[\'’])?[- ](?:crates?|box(?:es)?|markets?|warehouses?|wharf|wharves|docks?|quays?|piers?|'
                     r'barns?|stores?|factor(?:y|ies)|canner(?:y|ies)|smokehouses?|halls?|auctions?|'
                     r'yards?(?!\s+(?:from|away|off|ahead))|'
                     r'tanks?|counters?|stalls?|bowls?|ponds?|hooks?|nets?|farms?|'
                     r'scales?|shops?|bones?|baths?|cages?|houses?|hutch(?:es)?|coops?|pens?|kennels?|stables?|troughs?|'
                     r'flaps?|feeders?|droppings|nests?|webs?|wire|statues?|figurines?|prints?|skulls?|tracks?|hair|food|'
                     r'beds?|baskets?|leads?|collars?|doors?|grid|sheds?|fat|litter|traps?|run|sty|iron|leg|'
                     r'chestnuts?|plants?|parsley|brass(?:es)?|hives?|holes?|eaten|eared|drawn|eyes?|egg|'
                     r'grey|gray|black|white|brown|blue|red|yellow|green|pink)\b)')
# "silk" is gear only next to a light word ("silk diffusion", "a silk overhead"); silk curtains are a thing in the place
SILK = (r'\bsilks?\s+(?:diffusion|diffuser|overhead|frame|scrim|butterfly|bounce|light\w*)\b|'
        r'\b(?:diffusion|overhead|butterfly|scrim)\s+silks?\b|\bthrough\s+(?:a|the)\s+(?:large\s+|white\s+)?silks?\b')
# a crane, rails or a studio in the place are things ("a rusted overhead crane", "grab rails", "a dance studio"); a camera
# crane, dolly rails and studio lighting are gear
GEAR = re.compile(SILK + r'|\b(tripod|softbox|reflector board|c-stand|light stand|dolly|camera rig|drone|film set|'
                  r'camera[- ](?:cranes?|rails?|tracks?|jibs?)|cranes? shots?|crane[- ]arms?|(?:on|from) (?:a|the) crane|'
                  r'(?:dolly|slider)[- ](?:rails?|tracks?)|'
                  r'studio[- ](?:lights?|lighting|backdrops?|strobes?|flash(?:es)?|set-?ups?|shots?|portraits?)|'
                  r'(?:photo|photography|film|tv|television)[- ]studios?|(?:shot|photographed|lit) in (?:a|the) studio)\b')
# "nothing" that says the place is empty or still is not a negation: "nothing moves", "nothing stands on the counter",
# "nothing but dunes and sky", "shelves that hold nothing", "a table with nothing on it"; any other "nothing" is ("nothing
# remains of the roof" names the roof that is gone)
NOTHING = (r'(?<!\bholds )(?<!\bhold )(?<!\bholding )(?<!\bcarries )(?<!\bcarry )(?<!\bwith )\bnothing\b(?!\s+but\b)'
           r'(?!(?:\s+else)?\s+(?:moves|moving|stirs|stirring|stands|lies|sits|hangs|rests)\b)')
NEG = re.compile(r'\b(?:no|never|not|without|nor|none|nobody|free of)\b|n\'t\b|' + NOTHING)
# a size in metres written short: "2 m", "4.5m", "1,5 m" (never the "35mm" of the film sentence)
METRE_ABBR = r'\d+(?:[.,]\d+)?\s?m'
# the device and its numbers: a card says where the view stands and how wide it is, never the camera or the lens; the
# 35mm of the film sentence is the film, not a lens
DEVICE = re.compile(r'\b(cameras?|lens(?:es)?|optics|focal length|field of view|full-frame\S*|anamorphic|aperture|'
                    r'viewfinder|camcorders?|\d+(?:\.\d+)?\s?mm\b(?! colou?r negative))', re.I)
BRANDS = re.compile(r'\b(\d{4}\s?k|kelvin|f/\d|f-stops?|t-stops?|\d+ stops?\b|white balance|lut|kodak|portra|'
                    r'cinestill|arri|alexa|red camera|leica|zeiss|cooke|panavision|unreal|octane|8k|4k|artstation)\b'
                    r'|\b(?:fujifilm|fujicolou?r|fuji[- ](?:film|velvia|provia|superia|eterna|acros|astia|pro|instax))\b')
# makes, chains and shops: a card names the thing plainly ("a chain coffee shop", "a 1970s Soviet saloon car"); the Volga river
# is a place, a Volga car is a make
MAKES = re.compile(r"\b(starbucks|mcdonald['’]?s|burger king|kfc|dunkin['’]?|coca-cola|pepsi|red bull|budweiser|heineken|guinness|"
                   r"carlsberg|jack daniel['’]?s|johnnie walker|smirnoff|marlboro|ikea|iphones?|ipads?|macbooks?|samsung|"
                   r"nike|adidas|gucci|prada|chanel|rolex|tesla|chevrolet|chevy|cadillac|mercedes(?:-benz)?|bmw|audi|"
                   r"volkswagen|porsche|ferrari|lamborghini|maserati|toyota|nissan|rolls-royce|bentley|land rover|"
                   r"range rover|harley-davidson|vespa|lada|zhiguli|moskvich|trabant|zil|uaz|kamaz|boeing|airbus|cessna|"
                   r"aeroflot|lufthansa|pan am|hilton|marriott|walmart|7-eleven|texaco|exxon|esso|nintendo|playstation|"
                   r"xbox|netflix|disney|lego|wurlitzer|zippo)\b"
                   r"|\bvolga\b(?=[- ](?:saloons?|sedans?|cars?|taxis?|estates?|limousines?|cabs?))"
                   r"|\b(?:gaz|soviet|old|black|white|a|an)[- ]volga\b|\bgaz-\d+")
CYRILLIC = re.compile('[\u0400-\u04ff]+')
# glossy and advertising words push the card toward a polished commercial picture; the card stays soft and matte
GLOSSY = re.compile(r'\b(glossy|high-gloss|shiny|gleam\w*|polished|glisten\w*|sparkl\w*|lacquered|mirror-like|'
                    r'mirror-finish|vibrant|vivid|stunning|breathtaking|gorgeous|beautiful|pristine|spotless|immaculate|'
                    r'luxur\w*|glamorous|punchy|brilliant|perfect(?:ly)?|hyper-?real\w*|'
                    r'ultra-?(?:realistic|detailed|sharp|hd)|award-winning|eye-catching|advertis\w*)\b')


def _paras(s):
    return [p for p in re.split(r'\n\s*\n', s.strip()) if p.strip()]


def _clauses(s):
    return re.split(r'(?<=[.;:!?])\s+|\n', s)


def _bare(clause, rx):
    """Hits of rx in a clause that no negation before them covers ("Never square-on, never symmetrical" is the rule)."""
    low = clause.lower()
    return [m.group(0) for m in rx.finditer(clause if rx is LETTERS else low) if not NEG.search(low[:m.start()])]


def _need(fails, low, phrases, msg):
    if not all(re.search(p, low) for p in phrases):
        fails.append(msg)


# a place named by a thing ("the boot room", "a flower shop"): the image model draws that thing in it (a door "to the boot
# room" came back with boots); a warning, never a FAIL
THING_PLACE = re.compile(r"\b(?:(?:boot|gun|map|trophy|coat|wine|cigar|clock|piano|billiard)\s+rooms?|"
                         r"(?:flower|book|toy|shoe|hat|clock|gun|lamp|candle|bread|cake|record|bicycle|wine)\s*(?:shops?|stores?|stalls?)|"
                         r"bookstores?|bookshops?|florists?)\b", re.I)
THING_PLACE_MSG = ('a place named by a thing ("%s"): the image model draws that thing in it; name the place without the '
                   'thing ("the small room off the hall", "the corner shop"), or name the thing on purpose in left, centre or right')


def lint(s, model=None, warns=None):
    """(words, fails) for a card prompt; Soul Cinema length warnings go to the list `warns` when given."""
    s = s.strip()
    low = s.lower()
    paras = _paras(s)
    body = ' '.join(paras[:-1]) if len(paras) > 1 else ''
    blow = body.lower()
    last = paras[-1].lower() if paras else ''
    modern = ('the exits and their clear approaches' in last or 'the palette follows the surfaces' in blow
              or 'gradually lowers contrast toward' in blow or 'high micro contrast' in blow)
    # Joey's optional closing sentence excludes synthetic artefacts. Keep the other
    # clauses under the normal checks, including negatives outside this finish.
    production_text = s
    if modern and len(paras)==7:
        photo_close = re.sub(
            r'(?i)\bnever clipping\b|\bno (?:CGI|rendered look|game-engine look|digital cleanliness|plastic surfaces|'
            r'waxy or smoothed skin|glossy AI sheen|oversharpening|HDR overprocessing)\b',
            '',paras[5])
        production_text = s.replace(paras[5],photo_close,1)
    # Optical finish language can include 'macro contrast' without changing the shot scale.
    scale_text = re.sub(r'\bmacro[ -]contrast\b','overall contrast',s,flags=re.I) if modern else s
    words = len(re.findall(r"[A-Za-z0-9'’-]+", s))
    fails = []
    if not s.startswith('Create a'):
        fails.append('must begin with "Create a"')
    first = low[:400]
    vfirst = NOT_VEHICLE.sub(' ', first)
    # a passage card looks one-point down the length of a corridor, a catwalk or an aisle (card_build.py kind passage)
    passage = bool(PASSAGE.search(first))
    room = bool(ROOM.search(re.split(r'\.(?:\s|$)', low, 1)[0])) and not VEHICLE.search(vfirst) and not passage
    vehicle = bool(re.search(r'\b(inside|interior of|cab of|cockpit)\b', first) and VEHICLE.search(vfirst)) and not passage
    other = bool(OTHER_WORLD.search(first))
    if model == 'soul' and warns is not None:
        if words > SOUL_WORDS:
            warns.append('%d words: Soul Cinema loses the light, the view and the exclusions over about %d words; keep every '
                         'thing the story needs and shorten the wording, or make the card on Seedream' % (words, SOUL_WORDS))
        if STREET.search(low) and not (room or vehicle):
            warns.append('a street or shopfront: Soul Cinema draws lettering, sign plates and passers-by there; make it on Seedream')
        if room:
            warns.append('a small room: Soul Cinema keeps the corner view but bends straight lines and lifts the light; Seedream holds both')
        if vehicle:
            warns.append('a vehicle interior: Soul Cinema moves the camera onto a seat or adds a passer-by; make it on Seedream')
        if other:
            warns.append('another world: Soul Cinema paints unearthly rock and adds lights that read as eyes; make it on Seedream')
        warns.append('Soul Cinema only on the user\'s request: Seedream holds the three-quarter view on every kind of place; Soul centres streams and roads')
    lead = re.split(r'\.(?:\s|$)', low, 1)[0]
    if warns is not None and not vehicle and 'closed all round' not in blow and \
            ((passage and HULL.search(lead)) or re.search(r'\b(?:hull|keel|fuselage|bilge)\b', lead)):
        warns.append('the inside of a hull or an enclosed vehicle: Seedream draws it open underneath; close it in the map '
                     '("The {place} is closed all round: its floor, its ceiling and its walls close it underneath, overhead and '
                     'on every side", card_build.py writes it unless `closed: false`)')
    if warns is not None:
        tp = sorted(set(x.group(0).lower() for x in THING_PLACE.finditer(body or s)))
        if tp:
            warns.append(THING_PLACE_MSG % '", "'.join(tp))
    if len(paras) < 5:
        fails.append('%d paragraphs: view, map, light, colour and tone, film, then the exclusions' % len(paras))
    prod = sorted(set(m.group(0).lower() for m in PRODUCTION.finditer(production_text)))
    if prod:
        fails.append('production words reach the image model (%s): write only in film and stills-photography terms (a still '
                     'photograph, an establishing view, a location photograph)' % ', '.join(prod))
    # view
    _need(fails, low[:400], [r'three-quarter', r'\bwide establishing\b'], 'the opening must say "one wide establishing three-quarter view"')
    if passage:
        _need(fails, blow, [r'one-point perspective', r'vanishing point', r'\bthird\b'],
              'a passage card is one-point down its length: "One-point perspective: ... run to one vanishing point at the far '
              'end, ..., which stands small on the left third of the picture"')
    else:
        _need(fails, blow, [r'two-point perspective|diagonal'], 'no picture-space view sentence ("Two-point perspective: that corner sits on the left third ...")')
        _need(fails, blow, [r'\bdegrees? off\b'], 'no viewpoint angle ("about forty degrees off the long front wall")')
    _need(fails, blow, [r'\bthe view stands\b'], 'no viewpoint sentence ("The view stands in the near corner, 1.6 metres above '
                                                  'the floor, about forty-five degrees off both walls.")')
    _need(fails, blow, [r'straight verticals', r'every line straight'], 'no "straight verticals and a straight horizon, every '
                                                                         'line straight right out to its edges"')
    _need(fails, blow, [r'\bwide view\b', r'degrees from side to side'], 'no width of the view ("The frame takes in a wide '
                                                                            'view, about 74 degrees from side to side")')
    _need(fails, blow, [r'focus sits on'], 'no named focus ("Focus sits on ...")')
    _need(fails, blow, [r'\b(?:metres|meters|' + METRE_ABBR + r') above\b'],
          'the viewpoint height in metres ("1.6 metres above the floor" or "1.6 m above the floor")')
    sizes = len(re.findall(r'\bmet(?:re|er)s?\b|\b' + METRE_ABBR + r'\b', blow))
    if sizes < 3:
        fails.append('fewer than three sizes in metres: %d found; write each size as a number with "metres" or "m" ("2 metres '
                     'tall", "4.5 m wide"), the camera height plus at least two real sizes on the map' % sizes)
    symm = [w for cl in _clauses(s) for w in _bare(cl, SYMM) if not (passage and w == 'one-point perspective')]
    if symm:
        fails.append('a symmetric or square-on view ("%s")' % '", "'.join(dict.fromkeys(symm)))
    close = [w for cl in _clauses(scale_text) for w in _bare(cl, CLOSE)]
    if close:
        fails.append('a close, detail, overhead or fisheye view ("%s")' % '", "'.join(dict.fromkeys(close)))
    # geography
    l = blow.find('frame left')
    c = blow.find('centre', l + 1) if l >= 0 else -1
    r = blow.find('frame right', c + 1) if c >= 0 else -1
    corner_map = bool(re.search(r'\bfar corner\b', blow) and re.search(r'\bleft of it\b', blow) and re.search(r'\bright of it\b', blow))
    if min(l, c, r) < 0 and not corner_map:
        fails.append('the map must read "On frame left ...", then "In the centre ...", then "On frame right ..." '
                     '(a room: "The far corner ... Left of it, ... Right of it, ...")')
    # a wall facing the camera is a rule for the inside of a place (a room or a hall in the corner form, a passage, a vehicle,
    # a cave); outdoors a building's back wall runs away at an angle like any other
    inside = (room or corner_map or passage or vehicle or 'of the inside of a real' in first or
              bool(ENCLOSED.search(re.split(r'\.(?:\s|$)', low, 1)[0])))
    wall = BACK_WALL.search(blow) if inside else None
    if wall:
        fails.append('"%s" is drawn facing the camera: name each wall by what it holds ("the long counter wall", "the short '
                     'window wall")' % wall.group(0))
    # a hall card (card_build.py's hall form) whose place says "room" ("a reading room") opens on the hall form, not the room's
    hall_form = HALL_FORM in (paras[0].lower() if paras else low)
    if room and not hall_form:
        _need(fails, first, [r'from one corner of the room diagonally across into the opposite corner'],
              'a room card opens on the corner view: "..., taken from one corner of the room diagonally across into the '
              'opposite corner: one wide establishing three-quarter view in two-point perspective."')
    if room:
        _need(fails, blow, [r'\bfar corner\b', r'\bruns? away steeply\b', r'\btoward the viewpoint\b',
                            r'growing (?:larger|wider|taller) as they come nearer'],
              'a room view is written as the picture: "The far corner ... stands on the left third ... Left of it, the short '
              '{wall} runs away steeply ...: {one or two things}. Right of it, the long {wall} runs from the corner toward the '
              'viewpoint ..., its things growing larger as they come nearer: ..."')
        _need(fails, last, [r'both walls run away from the corner at an angle'],
              'a room card closes with "Both walls run away from the corner at an angle"')
    if other:
        # the whole opening paragraph: a long description of the place pushes the second sentence past the first 400 characters
        _need(fails, paras[0].lower() if paras else first, [r'photographed on location', r'location photograph of a real place'],
              'another world reads as a real location: "a real, untouched {place} on another planet, photographed on location '
              'for a feature film ... It is a location photograph of a real place: real optics, real grain, real dust and '
              'weathering on every surface."')
    if GLOW_EYES.search(low):
        fails.append('glowing eyes: a place may glow, eyes never do')
    inv = sorted(set(INVENTED.findall(low)))
    if inv:
        fails.append('an invented place ("%s"): write it as a real place in its own region and era ("a real mountain village in '
                     'the Carpathians in the 1700s"); another world takes "a real, untouched {place} on another planet"'
                     % '", "'.join(inv))
    _need(fails, blow, [r'\b(door|doorway|gate|entrance|archway|opening|path|track|road|lane|steps|stair|alley|street|'
                        r'trail|hatch|tunnel|ladder|corridor|bridge|(?:mountain|high|narrow|the) pass\b|passage|airlock|ramp|'
                        r'exit|gangway|jetty|pier|trapdoor)'],
          'no way in or out named (a door, gate, path, steps)')
    _need(fails, blow, [r'\bstays? clear\b|\bstays? open\b'], 'no clear floor ("the floor between X and Y stays clear, about N metres across")')
    # light
    _need(fails, blow, [r'\bone (main )?source lights the place\b'], 'no "One source lights the place: ..." sentence')
    if modern:
        fails.extend(plate_art.lint(blow,last))
        _need(fails, blow, [r'keeps its own local colo', r'stays local to its source'], 'no local-colour sentence')
        _need(fails, blow, [r'the palette follows the surfaces'], 'no material palette')
        if len(paras)!=7:
            fails.append('a master needs seven paragraphs')
    else:
        _need(fails, blow, [r'\bclip(?:s|ping)? to (?:pure )?white'], 'the source\'s core does not clip to white')
        _need(fails, blow, [r'the shadows stay deep'], 'no "The shadows stay deep, holding only a trace of detail."')
        # tone, texture, colour, film
        if 'low-key' not in blow and DAY_TONE not in blow:
            fails.append('no tonal key: "A dim, low-key frame with low, soft contrast", or on a day card "A soft, low-contrast frame '
                         'inside the sunlit and the shaded areas, the highlights rolling off gently"')
        if not re.search(r'\bmuted\b', blow) and DESIGNED_PALETTE not in blow:
            fails.append('no muted palette ("The palette is muted: ...") or designed palette ("The palette is bold and designed, '
                         'each colour laid in broad, soft, matte fields: ...")')
        _need(fails, blow, [r'matte, with soft edges', r'every texture stays soft and matte'], 'no texture block ("matte, with soft edges ..."; "Every texture stays soft and matte: ...")')
        _need(fails, blow, [r'keeps its own local colo', r'stays local to its source'], 'no local-colour sentence')
        _need(fails, blow, [re.escape(FILM)], 'no film sentence ("Photographed on %s: ...")' % FILM)
    # the closing paragraph, once, at the end, in positive words
    _need(fails, last, [r'stands empty and still, waiting for its people', r'every person and animal is elsewhere',
                        r'every shape in it belongs to the place itself'],
          'the last paragraph lacks the empty-place sentence ("The {place} stands empty and still, waiting for its people: '
          'every person and animal is elsewhere, every shape in it belongs to the place itself, ...")')
    if modern:
        _need(fails,last,[r'lettering fields stay blank'], 'missing master lettering protection')
    else:
        _need(fails, last, [r'\bunmarked\b', r'\bplain (?:glass|ground)\b'],
              'the last paragraph lacks the blank-surface sentence ("Every surface carries plain, unmarked material: bare walls, '
              'blank boards, plain glass, every sign, plate and label a blank field of one flat colour.")')
    _need(fails, last, [r'the view stays three-quarter and asymmetrical'],
          'the last paragraph lacks "the view stays three-quarter and asymmetrical"')
    if not modern:
        _need(fails, last, [r'one light source, [^.:;]{1,80}, lights the whole place', r'every shadow keeps its depth',
                            r'small and round', r'every tone stays natural', r'every edge stays soft'],
              'the last paragraph lacks the look sentence ("One light source, {the source}, lights the whole place: every shadow '
              'keeps its depth, out-of-focus lights stay small and round, every tone stays natural, as the film records it, and '
              'every edge stays soft.")')
    neg = sorted(set(m.group(0).strip() for m in NEG.finditer(production_text.lower())))
    if neg:
        fails.append('negative words (%s): state what is there ("the place stands empty and still", "bare walls, blank '
                     'boards")' % ', '.join(neg))
    dev = sorted(set(m.group(0).lower() for m in DEVICE.finditer(s)))
    if dev and not modern:
        fails.append('camera or lens words (%s): say where the view stands and how wide it is ("The view stands in the near '
                     'corner", "a wide view, about 74 degrees from side to side"); a slot names the viewpoint "the viewpoint"'
                     % ', '.join(dev))
    ppl = sorted(set(m.group(0) for m in PEOPLE.finditer(SEAT.sub(' ', blow))))
    if ppl:
        fails.append('a person word before the last paragraph (%s) invites one in: name the space' % ', '.join(ppl))
    beasts = sorted(set(m.group(0) for m in ANIMALS.finditer(blow)))
    if beasts:
        fails.append('an animal before the last paragraph (%s) invites one in: the card is empty; animals come in the video '
                     'prompt' % ', '.join(beasts))
    gear = sorted(set(m.group(0) for m in GEAR.finditer(blow)))
    if gear:
        fails.append('crew or studio gear words get drawn (%s)' % ', '.join(gear))
    lett = [w for cl in _clauses(body) for w in _bare(cl, LETTERS)]
    if lett:
        fails.append('lettering in the description ("%s"): a sign is a plain painted board of one flat colour' % '", "'.join(dict.fromkeys(lett)))
    if BRANDS.search(low):
        fails.append('light numbers, a resolution tag or a brand ("%s")' % BRANDS.search(low).group(0))
    make = MAKES.search(low)
    if make:
        fails.append('a brand or make ("%s"): no brands and no names; name the thing plainly ("a chain coffee shop", '
                     '"a 1970s Soviet saloon car")' % make.group(0))
    cyr = CYRILLIC.search(s)
    if cyr:
        fails.append('Cyrillic reaches the image model ("%s"): write every slot in English' % cyr.group(0))
    gloss = sorted(set(m.group(0) for m in GLOSSY.finditer(blow)))
    if gloss and not modern:
        fails.append('glossy or advertising words (%s): name the material plainly ("worn chrome", "waxed oak"); the card '
                     'stays soft and matte' % ', '.join(gloss))
    if re.search(r'\b(directed by|in the style of|shot by)\b', low):
        fails.append('a name as a style instruction')
    if re.search(r'^(frame left|location map|map|light|camera|exclusions|negative)\s*:', s, re.M | re.I):
        fails.append('internal labels in the prompt')
    if vehicle and not re.search(r"every seat is empty, the driver['’]s seat included", last):
        fails.append('a vehicle interior card without "every seat is empty, the driver\'s seat included" in the last paragraph')
    if vehicle and not re.search(r'\bthrough (?:its|the|an?) (?:wide[- ])?open (?:[\w\'’-]+ ){0,3}(?:doors?|doorways?|'
                                 r'hatch(?:es)?|openings?|tailgates?|boot|trunk|gates?|ramps?|stair(?:s|way|head|well)?|'
                                 r'steps|gangway|airlock|hatchback|curtains?)\b', first):
        fails.append('a vehicle interior is seen from outside through an open door: "seen from the pavement through its '
                     'wide-open rear door on the kerb side, diagonally across the rear bench toward the driver\'s seat"')
    seat = re.search(r'\b(?:camera|view) stands (?:in|on) (?:the|a|one) [\w\s\'’-]{0,30}?\b(?:seat|bench|saddle)\b', blow)
    if seat:
        fails.append('the card viewpoint stands on a seat ("%s"): the video seats a person there; take it from the footwell '
                     'of an unused seat or through an open door, diagonally across both rows' % seat.group(0))
    return words, fails


EDIT_MAX_WORDS = 120      # a warning, never a FAIL
EDIT_LONG = 'longer edits tend to change more than the one thing; keep it to the one change'
YOUNG = re.compile(r'\b(?:child(?:ren)?|kids?|boys?|girls?|teen\w*|bab(?:y|ies)|toddlers?|schoolchildren|minors?|youngsters?|'
                   r'infants?)\b')
# "after a fire", "fire damage" and a fire escape name no burning fire
FIRE = (r"(?<!after a )(?<!after the )(?<!since the )(?<!before the )fires?(?![- ](?:escapes?|exits?|doors?|damage\w*|damaged|"
        r"blackened|gutted|stations?|brigades?|alarms?|extinguishers?|hydrants?|engines?|trucks?))")
# weather and natural light count: a flash of lightning, daylight, a dawn sky, embers (an edit once added a storm's light
# unflagged); "fills X with ... light" brings a source too
LIGHT_SOURCE = re.compile(r"\b(?:lamps?|lanterns?|torch(?:es)?|neon|candles?|bulbs?|spot ?lights?|flash ?lights?|head ?lights?|"
                          r"flood ?lights?|" + FIRE + r"|bonfires?|flares?|light sources?|glowing screens?|street ?lights?|moon(?:light)?|sun(?:light)?|"
                          r"lightning|thunderbolts?|daylight|starlight|sky ?light|(?:dawn|dusk|morning|evening|day|fire|lamp|candle) ?light|"
                          r"auroras?|northern lights|fireworks?|searchlights?|beacons?|lighthouses?|embers?|"
                          r"flash(?:es)? of (?:light|white|blue|lightning)|flash(?:es|ing)?)\b"
                          r"|\badd(?:s|ed|ing)?\b[^.;]{0,40}\blight\b|\bnew light\b|\bfill(?:s|ed|ing)?\b[^.;]{0,60}\bwith\b[^.;]{0,40}\blight\b", re.I)
# one change per edit: "the hour and the weather" is two; make the second edit on the first one's card
TWO_CHANGES = re.compile(r'\band\b|,|;|&|\bplus\b|\bas well as\b', re.I)
SECOND_CHANGE = re.compile(r'\b(?:also|as well|in addition|additionally|besides|plus)\b', re.I)
# an hour or a weather change that also moves things (a window opened, glasses fallen) holds a second change
THING_CHANGE = re.compile(r'\b(?:stands? (?:opened|open|ajar)|opened|swung open|(?:lie|lies|lying) (?:fallen|broken|on the floor)|'
                          r'fallen|broken|knocked (?:over|down)|overturned|tipped over|spilled|moved|pushed aside)\b', re.I)


def lint_edit(s, allow_light=False, warns=None):
    """An edit prompt for a second state of a card (hour, weather, damage, crowd): (words, fails); a length warning goes to
    the list `warns` when given."""
    s = s.strip()
    low = s.lower()
    words = len(re.findall(r"[A-Za-z0-9'’-]+", s))
    fails = []
    if not low.startswith('keep everything exactly'):
        fails.append('must begin with "Keep everything exactly"')
    m = re.search(r'\bchange only\b', low)
    if not m:
        fails.append('no "Change only" sentence')
    keep = low[:m.start()] if m else low
    miss = [w for w, rx_ in (('the geometry', r'\bgeometry\b'), ('the viewpoint', r'\bview ?point\b'), ('the light', r'\blight'),
                             ('the materials', r'\bmaterials?\b'), ('the things', r'\b(?:objects?|things?)\b'))
            if not re.search(rx_, keep)]
    if miss:
        fails.append('the kept part does not name %s' % ', '.join(miss))
    if words > EDIT_MAX_WORDS and warns is not None:
        warns.append('%d words: %s' % (words, EDIT_LONG))
    change = low[m.end():] if m else low
    if len(re.findall(r'\bchange only\b', low)) > 1:
        fails.append('two "Change only" sentences: one change per edit; make the second edit on the first one\'s card')
    subject = change.split(':', 1)[0].strip() if ':' in change else ''
    if subject and TWO_CHANGES.search(subject):
        fails.append('two changes in one edit ("Change only %s"): one change per edit; make the second edit on the first '
                     'one\'s card' % subject)
    tp = sorted(set(x.group(0).lower() for x in THING_PLACE.finditer(change)))
    if tp and warns is not None:
        warns.append(THING_PLACE_MSG % '", "'.join(tp))
    extra = SECOND_CHANGE.search(change)
    if not extra and re.match(r'the (?:hour|weather)\b', subject):
        extra = THING_CHANGE.search(change)
    if extra and warns is not None:
        warns.append('"%s" in the change: one change per edit; a second change belongs to its own edit' % extra.group(0))
    dev = sorted(set(x.group(0).lower() for x in DEVICE.finditer(s)))
    if dev:
        fails.append('camera or lens words (%s): keep "the viewpoint, the width of the view"' % ', '.join(dev))
    if not allow_light and not change.lstrip().startswith('the hour'):
        # a source the kept part already names ("the lamp still stands on the table") is not a new one
        # a clause that keeps the card's light ("the dawn light falls through the window exactly as before") names no
        # new source
        same = [(x.start(), x.end()) for x in re.finditer(r'[^.;]*\b(?:as before|exactly as|the same|stays|stay|still|remains?|'
                                                         r'unchanged|kept)\b[^.;]*', change)]
        hit = next((h for h in LIGHT_SOURCE.finditer(change) if h.group(0).lower() not in keep and
                    not any(a <= h.start() < b for a, b in same)), None)
        if hit:
            fails.append('a new light source in the change ("%s"): the card\'s light stays, or pass --allow-light for an '
                         'hour change' % hit.group(0))
    if BRANDS.search(low) or MAKES.search(low):
        fails.append('light numbers or a brand')
    if CYRILLIC.search(s):
        fails.append('Cyrillic reaches the image model ("%s"): write the edit in English' % CYRILLIC.search(s).group(0))
    if re.search(r'\b(directed by|in the style of)\b', low):
        fails.append('a name as a style instruction')
    prod = sorted(set(m.group(0).lower() for m in PRODUCTION.finditer(s)))
    if prod:
        fails.append('production words reach the image model (%s)' % ', '.join(prod))
    if GLOW_EYES.search(low):
        fails.append('glowing eyes: a place may glow, eyes never do')
    young = sorted(set(m.group(0) for m in YOUNG.finditer(low)))
    if young:
        fails.append('a word that reads under-age (%s): a crowd is adults at their own business' % ', '.join(young))
    return words, fails


# 1.2.5: the lint's rules of taste, by the start (or a phrase) of the message. Under `rewrite: "advise"` each prints as
# advice and the card passes; the card's structure, a brand or a name, Cyrillic and an under-age word still fail.
TASTE = ('fewer than three sizes in metres', 'a symmetric or square-on view', 'a close, detail, overhead or fisheye view',
         'is drawn facing the camera', 'glowing eyes', 'an invented place', 'negative words', 'camera or lens words',
         'a person word before', 'an animal before', 'crew or studio gear', 'lettering in the description',
         'glossy or advertising words', 'the card viewpoint stands on a seat', 'production words reach',
         'two "Change only" sentences', 'two changes in one edit', 'a new light source in the change')

# 1.2.5 (intent first): `rewrite` "advise" keeps the design as it stands: a rule of taste prints as advice and the
# output is written; "fix" is this script as shipped. The spec's field wins, then env SCENE_REWRITE, then `rewrite` in the scene
# engine's engine_defaults.json, else "fix".
def rewrite_mode(spec=None):
    v = spec.get('rewrite') if isinstance(spec, dict) else None
    if isinstance(v, str) and v.strip().lower() in ('advise', 'fix'):
        return v.strip().lower()
    env = (os.environ.get('SCENE_REWRITE') or '').strip().lower()
    if env in ('advise', 'fix'):
        return env
    here = os.path.dirname(os.path.abspath(__file__))
    try:
        with open(os.path.join(here, '..', '..', 'cinedance-scene', 'scripts', 'engine_defaults.json'), encoding='utf-8') as fh:
            d = str(json.load(fh).get('rewrite') or '').strip().lower()
    except (OSError, ValueError):
        d = ''
    return d if d in ('advise', 'fix') else 'fix'


def split_taste(fails, mode=None):
    """(fails that stand, advice): under "advise" a rule of taste leaves the fails."""
    if (mode or rewrite_mode()) != 'advise':
        return list(fails), []
    soft = [f for f in fails if any(t in f[:160] for t in TASTE)]
    return [f for f in fails if f not in soft], soft


def main(argv):
    edit = '--edit' in argv
    allow = '--allow-light' in argv
    model = None
    if '--model' in argv:
        i = argv.index('--model')
        model = argv[i + 1] if i + 1 < len(argv) else None
        argv = argv[:i] + argv[i + 2:]
        if model not in ('seedream', 'soul'):
            print('unknown model %r (seedream, soul)' % model)
            return 2
    paths = [a for a in argv if a not in ('--edit', '--allow-light')]
    if not paths:
        print(__doc__)
        return 2
    bad = 0
    for p in paths:
        with open(p, encoding='utf-8') as f:
            text = f.read()
        name = p.replace('\\', '/').split('/')[-1]
        parts = [t for t in re.split(r'\n-{3,}\n', text) if t.strip()] if edit else [text]
        for k, t in enumerate(parts):
            warns = []
            words, fails = lint_edit(t, allow, warns) if edit else lint(t, model, warns)
            fails, advice = split_taste(fails)
            label = name if len(parts) == 1 else '%s#%d' % (name, k + 1)
            print('%s  %s  %d words' % ('OK  ' if not fails else 'FAIL', label, words) + ('' if not fails else '  -> ' + '; '.join(fails)) +
                  ''.join('\n      advice: ' + w for w in advice) + ''.join('\n      warn: ' + w for w in warns))
            bad += bool(fails)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
