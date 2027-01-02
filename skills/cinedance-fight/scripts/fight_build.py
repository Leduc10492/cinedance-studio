#!/usr/bin/env python3
"""Builds the fight beats of a higgsfield-scene-prompt-skill spec from exchange cards (standard library only).

    python3 -I scripts/fight_build.py fight.json              # the whole spec, with `beats`, on stdout
    python3 -I scripts/fight_build.py fight.json --beats      # the beats only (paste them into a spec)
    python3 -I scripts/fight_build.py fight.json --out FILE   # write the spec to FILE
    python3 -I scripts/fight_build.py fight.json --check      # the FIXES only
    python3 -I scripts/fight_build.py part.json --bible FILE  # a part whose `place` is a key of the bible
    python3 -I scripts/fight_build.py fight.json --acting-stub acting.json   # higgsfield-acting-director-skill's spec for this fight
    python3 -I scripts/fight_build.py fight.json --acting form_a.json --out scene.json   # fight + acting, one spec

1.6.0 (22.11, live handheld camera): a fight shot runs 2-3 s with one or two events, ten cuts or more per 30 s;
the size follows the beat (`chest` for hand blows and grabs, `close` for the peak, `full` for kicks, throws, falls and
a hit on the place, `medium` for blows low on the body), at least 30 % of the shots `chest` or closer (1.6.2: `close`
or `tight`), one `wide` at most; the angle defaults to the attacker three-quarter from the side of the blow (`three_quarter`; `ots`,
`along_arm` where a set-up stands behind a shoulder), a profile once at most;
the camera stays handheld (no `opener`, no still or locked shot, `regime` handheld); `do` writes the shot's first
event at its second and the next one as "then" (`seconds: "all"` keeps every second); the read keeps its second.

1.6.1 (22.11, the line, the place, the face): forced set-ups keep one side of the line between the two fighters: the
builder pins that side (`blocking.line_side`, the side of the first forced set-up) and drops a forced set-up that stands
across the line from the shot before (NOTE K-AXIS: the engine picks one on the kept side); a crossing on the peak, a fall,
a throw or a turn is written as the engine's own `blocking.cross` (one per 15 s; a card's `cross: true` always crosses,
`cross: false` never); a card with only `env` (a fall, a throw, a crash into the place, no blow) builds as `confront`,
and a fall or a drive into a named thing of the place counts as a hit on the place (K-ENV); a hit shot `chest`, `close`
or `tight`, and the peak, frame the face that takes the blow: `force.on` = the receiver.

1.6.2 (22.11, the faces in the fight): a blow to the head (chin, jaw, face, nose, temple ...; 下巴, 脸, 鼻 ...) plays
`close` by default (1.6.1: `chest`), with `force.on` = the receiver; the 30 % rule counts `close` and `tight` only
(K-SIZE); CHECK K-AFTERFACE: the fight ends on a fall, a throw or a hit on the place and no later shot holds that face
close; CHECK K-GUARD: a shot's first event (the read, a step, a grab, a blow) comes over 0.6 s after its cut; the spec
carries `close_word: "texie"` (the engine writes `close` as 特写) unless the cards set it ("texie" or "jinjing").
Measured on renders (22.11): the engine's `chest` drew a face 0.15-0.18 of the frame height in a fight, `close` (近景)
0.10-0.18, a `listen` card close on the receiver after the fall 0.28-0.33.

1.2.5 (intent first): under `rewrite: "advise"` (the cards' field, env SCENE_REWRITE, or the scene engine's
engine_defaults.json) a rule of taste prints as ADVICE and the spec is written with the design as it stands; what the
builder cannot read and the stage-combat rules stay FIXes. A fighter with `kind: "animal"` has no age rule.

Exit 0 = clean (ADVICE, CHECK and NOTE lines may follow: a CHECK is advice to act on, a NOTE says what the builder did). A
stunt fight needs a hit on the place (`env`) per 15 s, a FIX; without the
stunt flag it is a NOTE. Exit 2 = FIXES, printed one per line like a lint ("FIX K-TEMPO exchanges[3]:
..."), and nothing is written; or a file that does not parse.

The input is a higgsfield-scene-prompt-skill spec with `exchanges` (the cards) in place of `beats`, and `stunt` (default true;
`fight: "stunt"`) or `pads: true` (`fight: "pads"`); `world` ("ground", "zero_g", "underwater") sets the physics of the
default reactions; `struggle_only: true` for a clip of grabs with no blow. Every text is "en", ["en", "zh"] or
{"en", "zh"}; a timed text is [t, "en", "zh"] ("at 2.4s ..." / "2.4秒时..."). A card:
  attacker, receiver, t (the beat, whole seconds), type ("hit"; "confront", "listen" ... pass through)
  code, contact (the contact second), target (the part hit), do     one blow; or
  blows: [{code, t, on, do, reaction, by, contact: false, sep}]    1-3 blows (a partner's move: "by"; a parry or a
                                                                    step that is no blow: "contact": false; "sep"
                                                                    joins it to the clause before: [", and ", "，"];
                                                                    "reaction": the receiver's answer to that blow)
  open (the start state), read [t, en, zh] (`by`), why, body (`contact.cause`), reaction (`contact.end`),
  part (`contact.part`), targets (`target` of 2+ blows), power ("firm"), frame (the shot size: "chest" for body blows
  and grabs, "close" for the peak and a blow to the head, "medium" for blows low on the body, "full" for kicks, sweeps,
  throws, falls and a card that is only a hit on the place), angle ("three_quarter" by default), setup, peak, env [t, en, zh] (a hit on the place: names the thing), grab [[t, en, zh], ...]
  (a grab, clinch or bind: the grip and the pulls, no blow; built as `confront`), weapon (true for a prop weapon the
  codes do not show), cross (true: the camera crosses the line in this shot; false: never)
A blow with no `do` gets the library's `move` sentence fitted to the pair (and a template in Chinese); `body` and
`reaction` default to the library's `contact` and `reaction`; every blow before the last gets its own reaction. A code
whose library text cannot make a clean sentence asks for `do`. Codes resolve through scripts/moves.py.
"""
import hashlib
import importlib.util
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_VERSION = '1.6.2'
# 1.6.1: the line between the fighters, a fall into the place, the face that takes the blow (22.11)
# 1.6.2: a blow to the head plays `close`; the 30 % counts close and tight only; K-AFTERFACE, K-GUARD; `close_word` (22.11)
ON_SIZES = ('close', 'tight')  # a hit shot this close frames the receiver's face (`force.on`); a `chest` hit is left to
# the scene engine (2.4.2 frames the receiver there unless a neighbouring shot already holds that face: B-REPEAT)
# 1.6.2: a blow to the head (the last counted blow's target, or the card's `part`) plays `close` by default
HEAD_EN = re.compile(r"\b(?:chin|jaws?|jawline|jawbone|mandible|face|nose|nostrils?|mouth|lips?|teeth|tooth|cheeks?|cheekbones?|"
                     r"temples?|eyes?|eyelids?|eye socket|orbital(?: bone)?|brows?|eyebrows?|forehead|ears?|earlobes?|head|"
                     r"skull|scalp|helmet)\b", re.I)
# "eye-level ribs", "at head height": a height, not the head; a strike's own name before the target ("a jab to the chin",
# "just below the eye"): dropped before the place word cut
HEAD_EYE_LEVEL = re.compile(r"\b(?:eye|head|chin|face)[- ](?:level|height|high)\b", re.I)
HEAD_LEAD_EN = re.compile(r"^(?:(?:a|an|the|one|his|her|their)\s+)?(?:(?:short|straight|lead|rear|right|left|hard|quick|"
                          r"snapping|looping|tight)\s+)*(?:jab|hook|cross|uppercut|punch|blow|strike|slap|elbow|knee|"
                          r"headbutt|straight|shot|chop|palm strike|hammerfist|backfist)s?\s+(?:to|on|into|at|onto|across|"
                          r"against)\s+|^(?:just|right|slightly|squarely|flush|clean|hard|straight|low|high)\s+", re.I)
HEAD_ZH = re.compile(r'下巴|下颌|下颚|颌|脸|面颊|面门|面部|鼻|嘴|唇|牙|腮|颧|太阳穴|眉|额|脑门|印堂|人中|耳|(?<!肚脐)(?<!腰)眼|头部|头顶|头侧|'
                     r'头上|头颅|后脑|脑袋|^头$|的头$')
# the target is the noun before a place word ("forearms in front of his face", "gloves at his temples", "a guard at head
# height"), and a weapon, a guard or a hand part named with a head word is no head ("the head of his staff", "the face of
# the shield"); in Chinese the head noun is the last one ("他脸前的护臂"), unless it is a place on the part ("下巴的侧面")
HEAD_CUT_EN = re.compile(r"\s+(?:in front of|at|near|by|beside|above|below|over|under|behind|across|to|toward|towards|with|"
                         r"past|around|against|before|between|from|level with)\s.*$", re.I)
HEAD_NOT_EN = re.compile(r"\b(?:staff|stick|sword|blade|shield|axe|hammer|club|bat|mace|spear|pole|cane|baton|shaft|tonfa|"
                         r"hilt|knife|dagger|guard|gloves?|mitts?|pads?|forearms?|arms?|hands?|palms?|fists?|wrists?|elbows?|"
                         r"shoulders?|straps?|collars?|scarf|scarves|hats?|caps?|hoods?|ribbons?|bands?)\b", re.I)
HEAD_NOT_ZH = re.compile(r'棍|棒|杖|剑|刀|盾|斧|锤|枪|矛|护臂|护架|拳套|手套|手靶|前臂|胳膊|手臂|手掌|手腕|拳|肘|肩')
ZH_PLACE_ON = ('侧面', '一侧', '正面', '下面', '上面', '下方', '上方', '中间', '正中', '尖', '边缘', '部位', '位置', '部分')
CLOSE_WORDS = ('texie', 'jinjing')     # the engine's Chinese word for `close`: 特写 (1.6.2 default) or 近景 (the old one)
CLOSE_WORD = 'texie'
GUARD_MAX = 0.6                        # K-GUARD: a shot's first event (read, step, grab, blow) by +0.6 s after its cut
CROSS_EVERY = 15.0                     # one deliberate crossing of the line per 15 s (a card's `cross: true` beyond it)
# a body driven, thrown or falling into a thing of the place (a hit on the place with no strike of its own): the verb, up
# to four words (the one moved, "back", "sideways"), the preposition, then the thing up to the next comma
INTO_PLACE = re.compile(r"\b(?:falls?|fell|falling|tips?|tipping|tipped|topples?|toppling|toppled|tumbles?|tumbling|tumbled|"
                        r"crash(?:es|ed|ing)?|slams?|slammed|slamming|thuds?|thudded|thudding|stumbles?|stumbled|stumbling|"
                        r"staggers?|staggered|staggering|reels?|reeled|reeling|sprawls?|sprawled|sprawling|lands?|landed|"
                        r"landing|flies|flew|flung|hurl(?:s|ed)?|thrown|throws?|threw|knock(?:s|ed)?|driven|drives?|drove|"
                        r"shoves?|shoved|push(?:es|ed)|rams?|rammed|goes|went|pitches|pitched|plunges?|plunged|collapses?|"
                        r"collapsed|crumples?|crumpled|bounces?|bounced|smash(?:es|ed)?|bang(?:s|ed)?)\b"
                        r"((?:\s+[\w'@-]+){0,4}?)\s+(?:into|onto|against|over|through|across|off)\s+([^,;.:]{1,80})", re.I)
# a body part that meets the place ("his back hits the van")
BODY_HITS = re.compile(r"\b(?:back|head|shoulders?|body|hips?|spine|side|face)\s+(?:hits?|smacks?|cracks?(?:\s+against)?|meets?|"
                       r"bangs?(?:\s+against)?)\s+([^,;.:]{1,60})", re.I)
WATERS = ('water', 'pool', 'pond', 'river', 'canal', 'sea', 'lake', 'vat', 'tank', 'trough', 'fountain', 'tub', 'bath',
          'puddle', 'dye', 'mud')
# the turn of a body that swings the line round (a whip, a spin)
TURN_WORDS = re.compile(r"\b(?:whips?|whipped|spins?|spun|swings?|swung|wheels?|wheeled|pivots?|pivoted|twists?|twisted|"
                        r"turns?|turned)\s+(?:(?:him|her|them|@\w+)\s+)?(?:round|around)\b|\bwhip[- ]around\b", re.I)
# 1.6.0: the live handheld fight camera (22.11)
SHOT_MIN, SHOT_MAX = 2, 3              # a fight shot runs 2-3 s
EVENTS_MAX = 2                         # one or two events per shot
CUTS_PER_30 = 10                       # ten cuts or more per 30 s
CLOSE_SHARE = 0.3                      # at least 30 % of the shots `close` or `tight` (1.6.2; 1.6.1: `chest` or closer)
FIGHT_SIZES = ('full', 'medium', 'chest', 'close', 'tight')    # a blow's shot (never `wide`, never the still `insert`)
CLOSE_SIZES = ('close', 'tight')       # 1.6.2: `chest` and `insert` no longer count (a fight `chest` drew a face 0.15-0.18)
PEAK_SIZES = ('close', 'tight')
PROFILE_ANGLES = ('two_profile', 'profile')
STILL_MOVES = ('locked', 'glide_along', 'glide_side')            # the engine's still and smooth moves
LOW_BODY = re.compile(r'\b(?:belly|stomach|gut|guts|abdomen|groin|thigh|thighs|legs?|knees?|calf|shin|ankle|foot|feet|hips?|waist)\b|'
                      r'腹|肚|大腿|小腿|膝|脚|胯|腰', re.I)
POWERS = ('tap', 'light', 'firm', 'full')
WORLDS = ('ground', 'zero_g', 'underwater')
NO_BLOW_KINDS = {'defence', 'footwork', 'stance', 'drill', 'trap', 'control', 'grapple', 'other'}
BLADE_STYLES = {'IA', 'KAT', 'HL', 'HF', 'FEN', 'JN', 'DAO', 'BL', 'KN', 'QG', 'PL'}
GUN_STYLES = {'GF', 'GFP', 'PRJ'}
WEAPON_STYLES = BLADE_STYLES | GUN_STYLES | {'KD', 'JO', 'GN', 'FAN', 'NUN', 'SAI', 'TON', 'ST', 'IW', 'FL', 'FCS', 'ARN'}
GUARD_WORDS = re.compile(r'\b(?:staff|stick|sticks|blade|sword|guard|shield|pole|cane|baton|shaft|scabbard|sheath|tonfa|'
                         r'crossguard|hilt|knife|dagger|spear|floor|ground|stones?|concrete)\b', re.I)
HAND_WORDS = re.compile(r'\b(?:hand|wrist|fingers?|grip)\b', re.I)
# the knife arm: a defence on the arm that holds the blade is stage combat (a forearm on the knife wrist)
ARM_WORDS = re.compile(r'\b(?:wrists?|forearms?|arms?|hands?|elbows?|fingers?|grip)\b', re.I)
ARM_DEFENCE = re.compile(r"\b(?:forearms?|hands?|palms?|arms?)\b(?:\s+[\w'-]+){0,3}?\s+(?:meets?|meeting|catch(?:es)?|catching|"
                         r"jams?|jamming|blocks?|blocking|press(?:es)?|pressed|pressing|on|against|across|stops?|stopping|"
                         r"traps?|trapping|checks?|checking)\s+(?:[\w'@-]+\s+){0,3}?(?:wrists?|forearms?|arms?|hands?)\b", re.I)
WEAPON_ARM = re.compile(r'\b(?:knife|blade|sword|weapon|dagger|spear)\s+(?:wrist|arm|hand|forearm)\b', re.I)
TORSO = re.compile(r'\b(?:belly|stomach|gut|guts|abdomen|chest|ribs?|side|back|spine|neck|throat|heart|lungs?|kidneys?|'
                   r'liver|face|cheek|eyes?|head|skull|thigh|legs?|groin|hips?|shoulders?|body|flesh|torso|waist|'
                   r'midsection|collarbone|jaw|chin|temple|knee|calf|shin|middle)\b', re.I)
BLADE_N = r"(?:knife|knives|blade|blades|sword|swords|point|tip|edge|dagger|steel|longsword|katana|sabre|saber|spearhead|spear|dao|jian|rapier|foil|bayonet)"
BODY_IN = r"(?:belly|stomach|gut|guts|abdomen|chest|ribs?|side|back|spine|neck|throat|heart|face|cheek|thigh|leg|groin|hip|" \
          r"shoulder|arm|forearm|body|flesh|torso|waist|midsection|middle)"
VERB_IN = r"(?:sinks?|sunk|sinking|drives?|driving|plunges?|plunging|buries|buried|burying|pushes|pushing|slides?|sliding|" \
          r"thrusts?|thrusting|sticks?|jams?|runs?|digs?|goes|going|enters?|entering|pierces?|piercing|punctures?|" \
          r"slash(?:es|ing)?|slices?|slicing|cuts?|cutting|carves?|opens?|rakes?|draws?|bites?|biting)"
# a blade entering a body, the blade as the subject ("the point slides into his side") or as the object ("sinks the knife
# deep into @tomas's belly"); a pommel or a hilt driven into a padded shoulder is a blunt blow
BLADE_IN = re.compile(r"\b%s\b(?:\s+[\w-]+){0,3}?\s+%s\b|\b%s\s+(?:(?:the|his|her|their|its|a|an)\s+)?(?:[\w-]+\s+){0,2}?%s\b"
                      r"(?:\s+[\w-]+){0,3}?\s+" % (BLADE_N, VERB_IN, VERB_IN, BLADE_N), re.I)
BLADE_IN_TAIL = re.compile(r"^(?:[^;,.]{0,40}?)\b(?:into|through|inside|in|across)\s+(?:(?:@\w+'s|his|her|their|the|a|an)\s+)?"
                           r"(?:[\w-]+\s+){0,2}?%s\b" % BODY_IN, re.I)
HEIGHT = re.compile(r'\b(?:at|to)\s+(?:chest|waist|head|shoulder|knee|hip|eye|neck|belly)\s+(?:height|level)\b', re.I)
ZH_BLADE_IN = re.compile(r'(?:刀|剑|刃|匕首|枪尖|刀尖|剑尖)[^，。；]{0,12}?(?:扎进|刺进|插进|捅进|没入|刺入|扎入|插入|捅入|割开|划开|砍进|切进)|'
                         r'(?:扎进|刺进|插进|捅进|刺入|扎入|插入|捅入)[^，。；]{0,6}?(?:腹|胸|肚|背|脖|喉|腰|肋|身体|心口)')
STOCK_THINGS = ('wall', 'car', 'door', 'table', 'machine', 'chair', 'chairs', 'bin', 'bins', 'van', 'truck', 'crate', 'crates',
                'pallet', 'pallets', 'fence', 'rail', 'railing', 'counter', 'shelf', 'shelves', 'locker', 'lockers', 'window',
                'pillar', 'post', 'gate', 'bench', 'barrel', 'desk', 'bar', 'forklift', 'container', 'stall', 'cart',
                'bonnet', 'hood', 'shutter', 'mirror', 'sink', 'stairs', 'banister', 'boxes')
MARK_STOP = {'the', 'and', 'with', 'its', 'his', 'her', 'their', 'from', 'into', 'onto', 'over', 'under', 'row', 'side',
             'edge', 'top', 'back', 'front', 'end', 'one', 'two', 'all', 'off', 'near', 'far', 'left', 'right'}
NEG = re.compile(r"\b(?:not|no|never|without|nothing|nobody|none|cannot)\b|n't\b", re.I)
SIMILE = re.compile(r'\b(?:like a|like an|as if|as though)\b', re.I)
CREW = re.compile(r"\b(?:cameras?|lens(?:es)?|crew|tripods?|drones?|dolly|dollies|gimbals?|steadicams?|operators?|"
                  r"cranes?(?!'s|-| stance| beak| style| kick| wing| form| hand| head| neck))\b", re.I)
WOUND = re.compile(r'\b(?:blood\w*|bleed\w*|gore|wound\w*|cuts? open|gash\w*|stab\w*|impal\w*|decapitat\w*)\b', re.I)
FIRST = re.compile(r"(?<![\w@])(?:I|I'm|me|my|we|our|us)(?![\w'])")
ZH_NEG = re.compile(r'(?<!会)不(?!锈钢)|没|别(?!人|处|的)|无|未(?!来)')
ZH_SIMILE = re.compile(r'像|好像|仿佛|似的|如同')
ZH_WOUND = re.compile(r'血|伤口|刺穿|捅进')
ZH_CREW = re.compile(r'摄影机|摄像机|相机|无人机|斯坦尼康|摇臂|稳定器|轨道车|三脚架|镜头(?=前|后|里|上|对准|跟|推|拉|摇|移|晃|贴|扫|边|外)')
GUN_SHOT = re.compile(r'\b(?:shoots?|shot at|fires? (?:at|into)|bullets?|gunshot)\b', re.I)
CJK = re.compile('[㐀-鿿]')
SEC_EN = re.compile(r'\bat (\d+(?:\.\d+)?)\s?s\b')
SEC_ZH = re.compile(r'(\d+(?:\.\d+)?)秒时')
# the engine's ZL15: two 时 in one clause ("5秒时 X 停下时，") stops the Chinese build
ZL15 = re.compile(r'\d+(?:\.\d+)?秒时[^，。；：\n]{1,24}(?<![报及小当同临平顿])时[，、]')
TAG = re.compile(r'@\w+')
# a fall: a body on the floor or on its knees; "knee" alone is a strike or a body part
FALL = re.compile(r'\b(?:kneel\w*|(?<!weight )(?<!strike )falls?(?! through| (?:back )?onto (?:the|his|her|their) (?:heels|toes|'
                  r'rear foot|back foot|front foot|lead foot))|fallen|down on|on the (?:floor|ground)|onto (?:the )?(?:floor|ground)|'
                  r'drops? to(?! cover| protect| the (?:ribs|side|waist|chest|hips?|belly|body|jaw|chin))|'
                  r'on (?:his|her|their) back|(?:on|to|onto) (?:one|a|his|her|their|both) knees?|'
                  r'knees? (?:down|to the (?:floor|ground)|on the (?:floor|ground)))\b', re.I)
# zero gravity: nobody stands, plants or falls
GRAVITY = re.compile(r"\b(?:plants?|planted|planting|stumbl\w*|falls? (?:to|on|onto)|on the (?:floor|ground)|"
                     r"(?:onto|to) the (?:floor|ground)|off (?:its|his|her|their) feet|onto the (?:heels|toes)|"
                     r"on (?:his|her|their) feet|kneel\w*|(?:on|to) (?:one|a|his|her|their|both) knees?)\b", re.I)
BLOW_WORDS = re.compile(r'\b(?:hits?|strikes?|punch\w*|slaps?|blocks?|parr\w*|kicks?|jabs?|chops?|elbows?|hooks?|knees?|fists?|'
                        r'uppercuts?|headbutt\w*|slams?|shoves?)\b', re.I)
ZH_BLOW = re.compile(r'出拳|挥拳|一拳|踢|肘击|膝撞|勾拳|直拳|拳头')
# the engine's hit verbs (higgsfield-scene-prompt-skill lib40.json `infer.hit`): in a confront beat they make the engine invent blows
ENGINE_HIT_EN = re.compile(r"\b(?:punch(?:es|ed)?\s+(?:him|her|@\w+|at|out|back|hard|twice|once|again|the (?:air|bag|pads?|wall|door|man|woman))|"
                           r"kicks? (?:him|her|them|@\w+|at|out at|the (?:bag|pad|pads|man|woman|door)|into (?:him|her|them|@\w+))|"
                           r"headbutts?|tackles?|(?:hits?|strikes?|slaps?|elbows?|knees?|shoves?|throws?) (?:him|her|them|@\w+)|"
                           r"swings? (?:at|the \w+ at)|throws? a \w+ (?:hook|punch|jab|kick))\b", re.I)
# "hooks a hand behind" is a grip, the wording a grab beat uses
GRAB_HOOK = re.compile(r"\bhooks? (?:a|one|both|his|her|their) (?:hand|hands|fingers)\b", re.I)
KICKISH = re.compile(r'\b(?:kick|sweep|throw|takedown|reap|trip|hip toss|suplex|slam)\b', re.I)
CARD_KEYS = {'attacker', 'receiver', 'who', 'to', 'with', 't', 'type', 'code', 'contact', 'target', 'do', 'blows', 'open',
             'read', 'by', 'why', 'body', 'reaction', 'part', 'targets', 'power', 'frame', 'angle', 'setup', 'force', 'peak',
             'env', 'grab', 'weapon', 'key', 'sfx', 'end', 'turn', 'face', 'listens', 'lands', 'say', 'thing', 'props', 'how',
             'wants', 'against', 'leak', 'hold', 'grip', 'acting', 'cross'}
BLOW_KEYS = {'code', 't', 'on', 'do', 'by', 'contact', 'sep', 'reaction'}
BUILDER_KEYS = ('exchanges', 'stunt', 'pads', 'world', 'struggle_only', 'acting', 'seconds')
CARRY = ('key', 'sfx', 'end', 'turn', 'face', 'listens', 'lands', 'say', 'thing', 'props', 'how', 'wants', 'against', 'leak',
         'hold')
ZH_NAMES = (
    (r'spinning back ?fist', '转身鞭拳'), (r'back ?fist', '鞭拳'), (r'knee', '膝撞'), (r'elbow', '肘击'),
    (r'head ?butt', '头槌'), (r'uppercut', '上勾拳'), (r'overhand', '过顶拳'),
    (r'hook kick', '勾踢'), (r'low kick|leg kick|calf kick', '低扫踢'),
    (r'body kick|mid(?:dle)? kick', '中段扫踢'), (r'head kick|high kick', '高扫踢'),
    (r'round ?house|round kick|turning kick', '扫踢'), (r'push kick|teep|front kick|front snap', '正蹬'),
    (r'side kick', '侧踹'), (r'back kick', '后踢'), (r'crescent', '摆腿'), (r'axe kick', '下劈腿'), (r'sweep', '扫腿'),
    (r'hook', '勾拳'), (r'jab', '刺拳'), (r'cross', '后手直拳'), (r'straight', '直拳'),
    (r'hammer ?fist', '锤拳'), (r'palm', '掌根击'), (r'knife ?hand|chop|shuto', '手刀'), (r'spear ?hand', '插掌'),
    (r'takedown', '抱摔'), (r'throw', '摔法'), (r'parry', '拍挡'), (r'block', '格挡'), (r'disarm', '缴械'),
    (r'thrust|lunge', '直刺'), (r'cut|slash', '劈砍'), (r'punch', '冲拳'), (r'kick', '踢腿'), (r'strike', '击打'))
ZH_KIND = {'strike': '击打', 'kick': '踢腿', 'weapon': '兵器击打', 'defence': '防守', 'grapple': '缠抱', 'control': '控制',
           'throw': '摔法', 'trap': '压手', 'footwork': '步法', 'stance': '架势', 'drill': '套路', 'other': '动作'}

# the default reactions, by world (positive lines: what the struck body does)
WORLD_REACT = {
    'ground': {'en': '{b} gives way with the force, one step back, the guard coming back up',
               'zh': '{b} 顺着{a}这一记{name}的力道让开，重心晃了一下，脚下又站稳'},
    'zero_g': {'en': '{b} drifts away with the force, the body turning slowly in the air, a hand reaching for a hold',
               'zh': '{b} 被{a}这一记{name}打得在空中慢慢翻转着飘开，一只手伸向能抓的地方'},
    'underwater': {'en': '{b} is pushed back slowly through the water, the arms trailing in the drag',
                   'zh': '{b} 被{a}这一记{name}推得在水里慢慢往后荡开，手臂在水的阻力里拖在后面'},
}
WORLD_SHORT = {
    'ground': {'zh': '{b} 被{a}这一记{name}打得一晃'},
    'zero_g': {'en': '{b} drifts back, turning slowly', 'zh': '{b} 被{a}这一记{name}打得在空中往后飘开'},
    'underwater': {'en': '{b} sways back slowly in the drag of the water', 'zh': '{b} 被{a}这一记{name}推得在水里慢慢往后一荡'},
}
# a grab beat builds as `confront`, which prints the grip as written: the builder adds the weight of the grip itself, in
# the words of the grab's kind (a drive, a drag, a hold on the place, a tie ...); never "together" (higgsfield-acting-director-skill reads
# people moving together as a chorus, A-UNISON) and never a weight line of a grip on a dive or a tie
GRIP_KINDS = ('drive', 'drag', 'anchor', 'clinch', 'control', 'dive', 'tie', 'grip')
WORLD_GRIP = {
    'ground': {
        'drive': ('the grip takes the whole weight at once: the legs behind the push drive and the feet giving ground skid',
                  '抓住的那一下就吃住了全部重量：推的一方双腿蹬地，退的一方脚下打滑'),
        'drag': ('the grip takes the whole weight at once: the arms haul, and the dragged body slides along the floor and '
                 'catches on it', '抓住的那一下就吃住了全部重量：手臂猛拽，被拖的身体贴着地面滑过去，又被地面挂住'),
        'anchor': ('the hold takes the whole pull at once: the arm locks straight and the shoulder takes the strain',
                   '抓住的那一下就吃住了全部拉力：手臂一下绷直，肩膀扛住这股劲'),
        'clinch': ('the grip takes the whole weight at once: chest to chest, each pull is answered a beat later, the feet '
                   'shuffling for balance', '抓住的那一下就吃住了全部重量：胸口顶着胸口，每一下拉扯都慢半拍才被顶回去，脚下来回挪着找重心'),
        'control': ('the grip takes the whole weight at once: the held arm strains against it, bending and locking',
                    '抓住的那一下就吃住了全部重量：被抓住的手臂顶着这股劲使劲挣，一弯一锁'),
        'dive': ('the dive carries the whole body: it lands flat with its full weight and slides to a stop',
                 '这一扑带着整个身体：整个人平平地砸下去，带着全部重量滑出去才停住'),
        'tie': ('the line takes the strain at once: it bites tight round what it binds, the knot hauled hard',
                '绳子一下吃住了劲：在捆住的地方勒紧，绳结被狠狠拽死'),
        'grip': ('the grip takes the whole weight at once, the feet driving and skidding under it',
                 '抓住的那一下就吃住了全部重量，脚下蹬地、打滑'),
    },
    'zero_g': {'grip': ('the grip takes the whole weight at once and both bodies turn slowly in the air around it',
                        '抓住的那一下就吃住了全部重量，两个身体在空中绕着它慢慢转动')},
    'underwater': {'grip': ('the grip takes the whole weight at once and both bodies sway slowly in the drag of the water',
                            '抓住的那一下就吃住了全部重量，两个身体在水的阻力里慢慢摆动')},
}
# the grab's kind from its own words (the grip, the pulls and the card's `open`), first match wins; a card's `grip` sets it
GRIP_RX = (
    ('tie', re.compile(r"\b(?:ties?|tied|tying|knots?|hitch(?:es)?|lash(?:es|ed|ing)?|binds?|bound|loops? of (?:the )?"
                       r"(?:line|rope|cord))\b", re.I)),
    ('dive', re.compile(r"\b(?:dives?|dived|diving|launches (?:herself|himself|themselves)|throws (?:herself|himself|themselves))\b", re.I)),
    ('anchor', re.compile(r"\b(?:wraps?|locks?|hooks?|clings?|hangs? on|holds? on|catches|grabs?)\b[^;,.]{0,40}?\b(?:round|around|"
                          r"onto|on to|over)\s+(?:the|a|an)\s+(?:[\w-]+\s+){0,2}(?:post|rail|railing|handrail|girder|strut|pipe|"
                          r"beam|ledge|ladder|pillar|stanchion|frame|bar|rung|edge)s?\b", re.I)),
    ('drag', re.compile(r"\b(?:drags?|dragged|dragging|hauls?|hauled|hauling|tows?|towed)\b", re.I)),
    ('drive', re.compile(r"\b(?:drives?|pushes|shoves|forces?|walks?|presses?|bulls?|rams?)\s+(?:her|him|them|@\w+)\b", re.I)),
    ('clinch', re.compile(r"\b(?:clinch\w*|collar tie|bear hug|headlock|chest to chest|(?:round|around) (?:his|her|their|@\w+'s) "
                          r"(?:neck|waist|body|back|head))\b", re.I)),
    ('control', re.compile(r"\b(?:clamps?|grips?|seizes?|catches|grabs?|holds?|traps?|pins?)\b[^;.]{0,40}?\b(?:wrists?|forearms?|"
                           r"arms?|hands?|ankles?|legs?|boots?)\b", re.I)),
)


def grip_kind(c, grab_en):
    """the kind of a grab card: its `grip`, else read from the grip, the pulls and the card's `open`."""
    if c.get('grip') is not None:
        return c['grip']
    text = ' '.join(x for x in grab_en if x)
    for kind, rx in GRIP_RX:
        if rx.search(text):
            return kind
    return 'grip'


def grip_line(world, kind):
    lines = WORLD_GRIP[world]
    return lines.get(kind) or lines['grip']


WORLD_CAUSE_ZH = '{a} 把全身的重量送进这一记{name}'
WORLD_CAUSE_EN = '{a} drives the {name} from the back foot through the hips'
# grips, throws and holds are no blows: named as what they are (摔, 勾腿, 过胯摔), never 这一记 / 打得; their cause is the hold
# and the work of the hips and legs; a clip whose coded moves are all of these kinds builds as `fight: "wrestle"`
GRAPPLE_KINDS = {'grapple', 'throw', 'control'}
WRESTLE_KINDS = {'grapple', 'throw', 'control', 'defence', 'footwork'}
ZH_GRAPPLE_NAMES = (
    (r'heel hook', None), (r'outside hook|inside hook|leg hook|foot hook|hooks? (?:the|his|her) (?:heel|leg)', '勾腿'),
    (r'hip throw|hip toss|over the hip', '过胯摔'), (r'leg pick|single leg|double leg|ankle pick|leg grab', '抱腿摔'),
    (r'lift', '抱摔'), (r'snap ?down', '下拉'), (r'underhook', '插抱'), (r'sprawl', '压身防摔'),
    (r'turn onto the back|turn over|pin', '翻压'), (r'sweep', '扫腿'), (r'trip', '绊腿'), (r'choke|strangle', '锁喉'),
    (r'arm ?lock|armbar|kimura|americana', '锁臂'), (r'collar|grip|tie', '抓握'), (r'throw|takedown', '摔'))
GRAPPLE_CAUSE_ZH = '{a} 双手抓牢，用胯和双腿把这一下{name}做到底'
GRAPPLE_CAUSE_EN = '{a} holds on with both hands and drives the {name} with the hips and legs'
GRAPPLE_REACT = {'en': '{b} is pulled off balance, one foot skidding, and fights to stand again',
                 'zh': '{b} 被{a}带得失了重心，脚下乱了一步，又挣着站稳'}
GRAPPLE_SHORT = {'en': '{b} is pulled off balance', 'zh': '{b} 被{a}带得重心一晃'}
THROW_REACT = {'en': '{b} is thrown off the feet and lands on the ground', 'zh': '{b} 被{a}这一下{name}摔倒在地'}

# real people, screen titles and brands, as sha256 digests of the lower-cased name (its words joined by one space), so
# no name is readable here; people and titles count when they start with a capital
NAME_CASED = frozenset((
    '09f573c4d341ccb82bb3c9e2f39103fec66c5289975e9c0d42313a9684c735d0', '0a9337f109bbddf537734ad4f8bc28131d87a90175602807ffaa247bfb5fae54',
    '0b0d2819bb631a6749b69aae40b688596b91e3028c9e682eaea10d975f864c4d', '0b23318e93bc788065a8e27022f1224e8505b68a1682d8aaecc06d0a0ef2fd5d',
    '0effe4ae78eee64f485ab43ab07b90f2fd5e929ec80a97ac633e4175398c3635', '109739d3f09a7f7e83964615488b54f307a0c6f8b22a1be433ead97fa24eb8e8',
    '10cedd52f75a43528f759cea04959237adb4dd5522fd5c5328d3473eded075d3', '12f06bc93647b0ab92e305851db89e82f53f83bfbf85fb8b8fc3539a122b1676',
    '13fce707f46da97d20d32c7f40eba3c3773a368b212d8165dda3c08180f8f144', '1532e76dbe9d43d0dea98c331ca5ae8a65c5e8e8b99d3e2a42ae989356f6242a',
    '17779b11c2c91adc26b5bd225475a49508fcf54569463c9e9577428e0c05ad51', '17fc19d5d0ffa46dbe6a1c7c57e969aa6d5760544d96d5f2b0e96a1f66c7ea4b',
    '1c7d083fc37c0056fd4e3afd372b7de49de039c564806f3f8ecadbffa4a27c40', '1f0df7bedd10026c87ea7dc452d646921204a7675767f8ceb30d30014fed1e06',
    '217325850091bb7c578f11f7e69085937b41c60a1d9cf67ca2280af851867c09', '2406ca03fee4958fcc0e553f21a46894b45419c83e3437162e8e2c848deaf992',
    '2b26b6da22ca61c8c988d5d8eeb7095fb44af529c3798a7feea246f66bab6711', '2bdf7cd89973a510385043bcfc6b2d88c41eafb0f8a196c405a31708dea7100c',
    '2cb2fc8e713354f87257fa192f859b464a2086ee7abe11bd8226cd50e34a8a88', '2fba57285dd3036c2a4b68f6e36abf07db3a473aa6d041b82b898b0ea92ec4c8',
    '31997aef76056cbfed98fd7b65288a6560d1179d97cbaadb73ba267f1ba254fa', '31da9b1dc410f077d2be5b33caa4c91821a1d76f83633b7f978f5570d693866a',
    '32dcf57b9ce6f743658e71910d579e6a9d2c8fbcc9eaaf7611193b4ad03a86e1', '336ab16eb6c3e9e26927818787f0159c12c62f22ce0076a591ccefae313edda7',
    '337b8d2c1e132acd75171f1acf0e73b20bc9541720d5003813f59ef0ad51f86f', '38868dc905f4d6d6de71dc05a83a876faeda1c0fc998ab582ac8bf62a47c4ae8',
    '3bdd0f9776169536efa7d558ffbc32a4b6175e2380e300d88ff3b709a26f6947', '3d65f100d66aaa3aef87b9ee239eb216e5f7403ca9ddf1d56e552761cab18da2',
    '3ed58504bfc045320e24aaca78ed83508f961fdd7a2dd561ce85799fb357a2db', '409ce523f58c7ba3869c9412ae909e462aa9eb370da41e6fce0fd8673b40391d',
    '412e330ddf72b70adbba2035fe52208a8cc1d5bcea044a61461e0d85468a5f10', '424b5b2c40a6a01cb544b6e667563d296533adf9c702bad6d5a8d68d13281e2a',
    '43136a6b3dcac62f7f7e5065f830f55ab05e60141e7da4f671d1da86e2275a57', '44bc6a887f10eb03d053c5b00189f29dac32a67cdc6f38343616d2ae4ba88894',
    '4bf55a9ce713ee0c1ca0a4d517cc5a5c3b83f7dd4dc5f9009b19b3346191e8cd', '4e804a151988178213f879cac061e5d81ef060948f7619806db80adb94f95b0c',
    '51584828f3533180cc35416bbb817622826c97d01346091d8377ff860631f3ae', '55670ca5d4f03286858d7e4374a328ece72957b2bd89e0f65c4d971d8874b721',
    '55a894a78e4fdfb04ffa10bd1cbe589f638f16b4a513c6d50fdc305f8031d070', '55c6ae61fcf6b4c32108078c9999aee42a0e76c45a5932dd26298c702747a301',
    '56731673be62d498435f8df54d85a9567896ed00d5a2eb06aa907a86b40bbbac', '5679d0595b84ae1e4d3550ddb60f669faaec302ccbca46bebdce05c1fb72557e',
    '56a70f9bfba5017a74dc0b74cf1d58df4ad3fa5691be8cab3bbbf27bed69a6f3', '573ef17b8d66b4f92fbdeee46e0b7b0f4b94bf5a5ff1e32342446c4d6c4680d0',
    '5851064e1a380e81768d5117c5146c6aa6b91c2673924e6010a27c71ab4edc2a', '5bfb650f4ec3c48c6c9f78663e893a0895ac8d30ab3aa82602eaf0dfb6a225f1',
    '5c1d1e662411f66c23bf85771a1bca0733372af52fb8fbce3e18259d4630f50b', '5c95c28cc040c651514ec16451b60fe668c8ffbcb82127a3f7a0885598c39414',
    '5d1ba971e3e6b6c1f0c9086b0b8c2a4b0c6874af04785703c329bffc0f7c5e01', '62122e95cfc4b4b482f3db00f3cf5fb2d128be8b956b20e4d475f767b7e2c857',
    '66187e92095a7e55a32192a999774b5cfc2bdd0d3ba131e5e5ee4ef562b3d6f4', '6e00cd562cc2d88e238dfb81d9439de7ec843ee9d0c9879d549cb1436786f975',
    '6efced6a7e04d1137ae7e833b91a4b7660fc985091525eae5bf656819a7f31f9', '704075fdac6d9f5f3658d2d4858f8c5002f6b87d89f7afcaca9d18f37d8a5425',
    '716645ee047e25e0f31e10561a59f3fc9e128c4cb73a07c9fb850d76755024dd', '71bc08f147202aba7c4884301b60039f80aa082ef8e88fe4ff89f8f02ba72e41',
    '7358bd4ec877e1b622397ab4f9706b76680348a2886bfc0a675ed0555085d0ea', '73774a74943d5e208319340d1e8228fb28326ead0a6cd3f83e9e1b1f08f2ecd5',
    '740dfb465db574abdb8071051f8aea631d2217ae1cec90be70b9f83b92cf0873', '7b01bc49ed72c4ab336519443fe0859ed8bb2b5333bee019c2fd6c56d3658511',
    '7b34871015cfc7535a9d32db5f28c1ad5e9a6e56a9002a0e444c9497be542bb5', '7b89e563009f16f9ce9b698ac3a244b5d57332cb0cd9e8cb69ed38f22e5ea4a3',
    '7c2071fc3dc532eee2b5ccd0206fa62ab110f8d3d17230156761d3a1e7c3dc34', '813c2ff7cfd0e7bdfd484fa584ede26dbbff75a8e9c89d5caef5bb47ead510e0',
    '8258eb4d6b8aceb84ed5a6ba388a09deb55e3c9fb6daa40c25c3f6093b52c732', '832b7b271e2cbf9c584c23ca8833aebc976ead300d9ecc4a3b1f3668b235c064',
    '86505085bb4773d538be62d71cb937cdeedd009e647e3fa5a968edf23b4c72a3', '891788ba20db794c493d3c5c161f7bab4469c863fcc38fe3d0b7cb07177e7d6e',
    '8ab91241ad19e4dc40e92f963dabebacba1e191a82e697996041604de7dca085', '8b2091a7c05056235fdd7b9354435db861f10e070559244f1d5b9e06d816d7e2',
    '8c56d8b1759868587ec156625e78934fab8e4165af3e812d7be01e30134a4cec', '8c6e80f6f6ccc174c2be227a5109aba82e93e61ddc79dc31bd0d5a83de9337c4',
    '8ecf863a19d9c0fb61e185be3717a8fc468c681bd333bcfcbc1f96e0e92fee69', '9570920de852c8f22521d85ce4b5003ec2cfddb280985531c5757bef61f3cc8a',
    '968e2d5b08687bf42997461cbdef6c844eabbf04f440cee888c95b864c2a4bcc', '9776943640d3782ea34307696903beac8e61b03f91094ad4b4fdaa3e1b79d029',
    '988465d28db4d902b53d9e902ea5d7bba65489f4aafdb2df4c271a9e4f6364a4', '98d4605d7e9c8ad44888490e55b93f780e464f53447516b1cbb6f075ba8221d9',
    '99541f50cc844101bfa9ae232cf5097a8b44e2b749655af2b52842037d12d976', '9a0ec78436a5360fbcdde039e9ad6a7d55168a4e06d8894f90cd836a97224043',
    '9be13f66ba6bb7146a468ea374db467e6f91a2fa9bc1578b87f852078bdd434e', '9c37c1b457ca9dbfa17050d34c4fd92fddaa3f6be02e1caeab6e8b9fb72be5af',
    '9c618f443273c78745094aacad404055cd648c0498cd77871698a3c615312ed9', '9ee02cf58b3e846af82f22021b1e21009f43e5214fce47dd6d600bec68c788f9',
    'a57bad59a7d2dd67ca58fbc91cc06724c4401476df8e3f2fdee5aa80a373bbf3', 'a8dd125444af192c7a0ee878d3d043abb2a22cccf9693d8045f497ef90a19429',
    'ac081de1f977469c173a9a15db5235ac9e77daaa0afd071057712f31a18779f5', 'ac57214f2933044ab6513ef8081672acd81c13023017135a5e72d10ad26be9f5',
    'ad5159b0167c93aa047d08b647585f2a69fb4c723437e3a5b4462e8d65fea035', 'ae50ad81a2d4006e372c0bd3220f24c377345455d0e980c3f0d94f0e5faf2561',
    'b00ef262afae566b51f740124a6b12d982a2cff1bbf2ab5632cb548e98da6feb', 'b4f989fabcee34c1ef1c3d92cb9c84f248bdede29705a5fd9fea9e0bc12d578c',
    'b5e2b060014037bff832c9fc23d9df4e2074626e8b518eddfc8513f6c1116488', 'b7cea4d88f4e75ec74ef9b3d8afeb8818dfb01d9214b76e8d915209faeaaa29f',
    'b825d7019d8252266d68d49e9bf9ff7526cc48bc2eb6f4c91672ccdb0740b218', 'b8510932dad3ddf0fc34661a0caf6674e5c0d672e3930c6a736424d4df0e8016',
    'b8cca97395d6540ab952aee96f21521c2688b804d97357697e9dd7d0b49b6bb2', 'bc02e7c85ba522ec5a3fe3d8374c1d5a084412473a6fff5b4720275c9edc1497',
    'be55aba498bfbedee3356ef7cbd6244ee4c6cbbdcebb6bcf82068324310c025f', 'c092418c8a41b38aec2605dc12ba785a7391a1e4e52687387cd0c3063bc7d9c5',
    'd2b8c1c0fdea9b1dc96056ac047039fd26bc035aef5317f9f88b6433f1f40d06', 'd4ec30487b2dfc9a6a410c37a4573c94b22996fb6f523a2776dec382b498145f',
    'd8052aeaaf78ffdd69a49785e7959ce071a57d13cf7ac79658e10a7ad49e558d', 'd8dc4c8561eb6b12907944d37ddb4ad5375dc05b796f63e6b93626c23bcbb920',
    'e763d2a097597014d37688bf831fc328e9315436dc97980c936c930748a48d58', 'e768ac38bd0fc724b2865d593b249695a550f4cdec7ff18ec733a0608c5b0a71',
    'e79bcb56f1c996341b5cc180e74a61d52f8cfd7c2bf931999a6fc47d18b454d6', 'ea5b01282ad0d7bd9ffeb64dfa5c6c94e889f298f1b0104a51f62aea799bd2ad',
    'ef53f72f70f30be5e86eaf3d14db24db71afd80d95e975d0ce6ea0d40b9eb827', 'f092e958de4917fdd74afb8cb05273726a7850c015a1ce8f5db8da18e3ed061a',
    'f4cfcba9dadb74001c795f25381c53a36d05f92c9022d59ee819ca4fd9da70a1', 'f5b15f076ac4bdbb5f7f05e86e21677718e97965261beee99c4eb6ae8d9ed163',
    'f684fea6f3c7a6f6f763cd7218fd1c927aa2b9ea2b6718c06e374b28c9944447', 'f6b92ee3797bea77a95dbb5f16232599caf98cdb8b852b66362ddbf3fb868f2e',
    'f77e4415fbe7485dc8f085b2a68990f6cb19c3bb5adccba9274c9b971b6d6a4f', 'fb79fe7a878b51d652456a2f62e3a17c2d20bdd69313553d6a8639d37995a469',
    'fc3021c3e715e03cef91577111ddf8731092b855461807b93d3117e8a0f7c9b9', 'fd3a7547bb001f78b6c3f0d72b947360f75fad2d1a0248ff62e4989a0cd353fb',
    'ffb29103283b6b9997b82997ed5a6a687f34bcfff7c07f33c715555942a30aa6',
))
NAME_ANY = frozenset((
    '030ad17f79e246d20db265cb6d4014c44a6070405c2ba7f735b7ef87a7f09dd0', '03c0cde911e126f8299da83c85b9ac826a3a948aaec82b38276f9e1486175650',
    '08bb42a30ca57f3455e11ac74fd30eae1196b25a9e7d634bfc5704d542ab7d20', '08d33503ee27d4c13055d0cefec5e730be4ef2e41cd6cfce434936ec1e7c9d4b',
    '09cf980b5ff304ac11b7f6d2c5c263da2a867425798ef5cc5d2ebcf55c4fcd23', '1af32fa0f14ba931c1711cb180a3a30d6169c544706d0018a7dea3fac9387337',
    '1b5cf2872377c106ab991c6ea68af4733138bef36f391d53f05046cd4aad4354', '1ddd46ad9b3d73cd83cee6dbcad906bdd5cf35b5c6c81b6d0c2bcc6246fff8cc',
    '218da48022942b6606be8bae03b518c1ea70bb10b17b78643a60f5df1e9c1486', '22ecf7d22f8824430e452f0baca2a5bc729ca63e2630d6de27b01123153a7539',
    '241c1e30ed886aa4a8f4248024be2ca1a221fe9773b52e2dca7891ff5771f399', '24e6654bfd1ab85bebb1f721a4be46e6fdb9ea8974d14442d3aaecd1f971fcbb',
    '27df9ed9a477af0fcfe369c8ef3474a75cebf357d8b421ca40f1de6cfd4cbb06', '3a4755288f75a7a696f0f02720cbf225a8d08bf0cce6a110930e48d376cd5f6e',
    '3dd6767bf30e2c9ac2b6bfe53fa9139650027ab02abd1fec8c15828a63b3c016', '3edcd35e890c351e71016b3391de4ced2924fcb05b798d635011b6b4cbb756e3',
    '448d6731ee98ea8d5c97cd651bb4bc3f390cd85b08c42b7316b7b27d99546d5f', '4ca310908afcf4b5c5323562f508f0cfe1b3ba60bc3b1b036f64c86b223332e6',
    '50b2676afbe30c833f43fedf384f115302474c88365501ad94ba93aec48777c6', '5330e8f20aac22d5c299072da2a36dd4945ff1eaa409442215c1c15492ffb2bc',
    '57ea17ba271513b251d5923da16aed0441fc26b978c9a72cf2f43fd0af5e066a', '5dd95c98aff2e783a09348f600def0d5e4e476f71e85e9be91de86aab36544cd',
    '647308d9030070514ac1045115ee02cd480270f0c20333f39ba612d6f08fa373', '693b286515bd1dd00865e7b60e4e53556537bbe4b1cc90ab608d94eb7c56fdc6',
    '6ad189ace456a83fade855d5a647cd8ad9e7966da4404b1187218dca3d9eddaa', '704920010b8fa885144b4df0dcc3650c74c9cb384e06a8c534f912a1c2f89169',
    '7119513a170e2e38831d03502ad75b9a75758cd9b3d282f5df8ceb9bc40165d3', '750bd39768d2b52a276a0f16e37e8d89cc51808ed2aee34292a613728c215aec',
    '86941fca35fa14701fd3313369b92cb0981dc9bf68e13ff097b62ee787e13d9a', '8dbb1fe7268af062c8355080af9ebb362c24be6c68b78290cb04fba6def7e0a4',
    'a33b59d9c133ec787b5158ddcc14325efe5a2e354559e9edce04f0a1a90cf725', 'aee0427d41aaabefabc7f018dd0b0b7274d7d9b789e78737692676058008416e',
    'b5b159009e72a357fd89fa82862ee2e854d7489154d36501fa9d0243dc7acd03', 'd47c40bea34483aafa4af5bd36af4f6adff17bda66d1cedbaf9c93e9bb9cf387',
    'f6b14498303776e7bc131cf72f2c2d1e9632fe15ba0faa483c54fc9a174757b0',
))
NAME_ZH = frozenset((
    '04f08bd24305a959516baa12b3ee24aa65b1f1788591ac0ee452efad80670d75', '0568d31a61477b07e4e8facf38c999b798a34053eca7bd6448171778f824d0a9',
    '060651b12cdc11bf7dc167192e0c0c6160174ecabf48772e9843c3d4a3472e77', '06681e148007f687e1833627af0813b39492458b3bc595fb8d23a3de00698d6b',
    '0ab39f586826a9ad87479649058514f8f39682dbd5282c67cdc3d87590a0afdc', '0e471175a61608ed2a2b45a562766cc7e277e21ec0b06aaec3ee8b901c84bfeb',
    '144e505a35066787bb08607b7dc9f3eb19bfa30ed19194e0d352fdc05b53e1ea', '1b4a9bec3f8a3c4d0ba87d2a408e985e102927ccd4cdc39e0a0c79688673dd6d',
    '281e8b4bcc184c6508829b646c5b3262141836d023aee92cccd89e89f2b43a5a', '286b50d4f73097abe7ac1433b460f0fee26bf4489eeac4fdda5799d3094c72a7',
    '2ba7141a279a3d8bab36d134577d7c79f3282acdda989f8513d5bde04a7c5532', '313c471d82b42a28b84c24fd5e27292fd1cef6faf830269f3748dd9668f77d1f',
    '3d2bfdbde7747bee4c66bc74b95763b0e02debb30a3ab88f57bf72b21cfbd3b3', '51502ef71a560b5d1f1a4e22567c224607a374d789ff61e559f4a1341d0a78aa',
    '535320da46397a78a591e466c48a9d057083fc7e045d9eeea423d0450535faa7', '71682d2230d53ee4a738455de13876bb92f0f43bb0817d4975e3da735e795be0',
    '73f9980e1add169b9afb8189c31fcafbec9e93165e202754f17f6fc689713dbe', '77c38f1e3eceb5ad3b5e85c7cc6897ac1bfdd86e80c215003eece2dc97ee282e',
    '77cefd8d3b5b78461bef9d0ceb6881978815ec21c8b59c6d251f87120132949a', '7f49d1f9737954d3ca1e2ba6d9f316f73ba957fecba121d3861e61530692ef3b',
    '8046f0af884f04bb9494962587d7f185477496591a5a3859f7b27cefc93cd4ed', '84282df98e3ae81cf7b50838430131dc1dab2dbbbec06258823c11582ccc36d3',
    '9380dd619b0b6e87c80dca87ea16abba5b5e248620a5b3a935f8a7c37d25194a', '93b586df2bf45c3693179454f82e6ce1f7cb9b9519235e50a675f0ba2ad4eb88',
    '93d3ca9d9602d52e64d50a0fa8f7a517b7cbd35a9604e7120ac2bb11e9e2ff57', '94948d00175c482efcce1b84e82eca7d1ccca354f59a34701326ffd18102f23c',
    '9cffe8334cdabf0ac6544b765e3f4ce93232ae64f33b1ff41092ba1845508565', 'b038b1aeb58be13db06830992c2b38eb2799d86c83a8eab07793e5da75cfb27c',
    'b9f3a0593e6f32b1358ce0fdc2e66236db00dfb2c678d6e05961f493b876c4f0', 'bde2621cfdb0f4a2d142a65ff3a6e001f2dffa8182ef658582770ce472e9fa52',
    'c257c35518c7f9d2eaea03d2e8dbc67839e26ff216ebff3c1b2baa34330adf2e', 'cf8b278f1e207b4bf1e41711c84da777cdc7fd7b277e3179a5d5b44034bc9925',
    'd816f72b10332ac5c1a98b1d96dea751838bb4c453def969873be2c261f7bcdd', 'd946f0e17d8a4063416b828f2862905c84cd9595031c3c356fcfc1ede152ad7f',
    'dc31ad340d2cf2d4a1b664e59de7d9d34a9ce6875e3598e81e5ed9e3d3d9dd69', 'dcfc42fb8f76849eba01972940c4a458022594f10c53e98a84f5373c82572b43',
    'dda3ed4fc2f4c5dc7b6603104eb7c49707cf59ce6386b37071cb08ef4964bfa3', 'ddadc7e89f7cd629cbd7eb21593e34bb4174cccaf25ff89831830e27184df8e4',
    'df89a75dbcaea0521f17ebd7b3ba8704e27af38e8e103d10c3c4456273bf8afd', 'e5695af6f033f56efa802c9b12b1c2ee76567b5d360a7fbf8e49da073a88d624',
    'e844e95c075613d37a42d6c08cc7a0efa0ac76f9fb2ee9431a41efea57b3371c', 'f0aee35694322b2f41b39e25b4a910986d9ea6f733b1a61e070f53f483e7b8a6',
    'f491bc01a0f8fdd1057e1c0a793537e8db6e68281e7e439a9b9d445116ae534c', 'f7460e0f35004f73fdfd0222c9d1465c3dcef11ce1f81ae75b7cde54a6a1a565',
    'f760b34ca27e6117af9941f690d5054b00734d8c9555ac9ebd390ed0621813be', 'fe1a4eafc97d948a7d543df242c3afe73ee11e94f603c8456f4ee75caed7262b',
    'feff0bdf7995d2a757ad0aef778f58bfe22d0f272e5b3763130514cc3ef21020',
))


# 1.2.5 (intent first): `rewrite` "advise" keeps the writer's fight as designed. A rule of taste (the length of a shot,
# the number of cuts, the sizes, the handheld camera, the tempo, the opening attack, the wording) prints as ADVICE and
# the spec is still written; "fix" is the builder as shipped, where each of them is a FIX and nothing is written. A
# field the builder cannot read (K-CODE, K-LANG, a missing second, a wrong sum) and the stage-combat rules (K-ADULT,
# K-STAGE, K-NAME, the weapon's power) stop the build in both. The cards' `rewrite` wins, then env SCENE_REWRITE, then
# `rewrite` in the scene engine's engine_defaults.json, else "fix".
def rewrite_mode(spec=None):
    v = spec.get('rewrite') if isinstance(spec, dict) else None
    if isinstance(v, str) and v.strip().lower() in ('advise', 'fix'):
        return v.strip().lower()
    env = (os.environ.get('SCENE_REWRITE') or '').strip().lower()
    if env in ('advise', 'fix'):
        return env
    here = os.path.dirname(os.path.abspath(__file__))
    try:
        with open(os.path.join(here, '..', '..', 'cinedance-scene', 'scripts', 'engine_defaults.json'), encoding='utf-8') as f:
            d = str(json.load(f).get('rewrite') or '').strip().lower()
    except (OSError, ValueError):
        d = ''
    return d if d in ('advise', 'fix') else 'fix'


def is_animal(rec):
    """a fighter the project's people record marks as an animal (`kind: "animal"`, as the scene engine reads it)."""
    return isinstance(rec, dict) and str(rec.get('kind') or '').strip().lower() == 'animal'


class SpecError(Exception):
    pass


def load_library():
    spec = importlib.util.spec_from_file_location('moves', os.path.join(HERE, 'moves.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.Library(mod.DEFAULT_LIB)


QUICK_TIMES = False


def fmt(t):
    if QUICK_TIMES and not isinstance(t, str):
        return ('%.4f' % float(t)).rstrip('0').rstrip('.')
    return t if isinstance(t, str) else '%.1f' % float(t)


def bil(v, where):
    if v is None:
        return None, None
    if isinstance(v, str):
        return v, None
    if isinstance(v, list) and 1 <= len(v) <= 2 and all(isinstance(x, str) for x in v):
        return v[0], (v[1] if len(v) == 2 else None)
    if isinstance(v, dict) and isinstance(v.get('en'), str) and set(v) <= {'en', 'zh'}:
        return v['en'], v.get('zh')
    raise SpecError('%s: a text is "en", ["en", "zh"] or {"en", "zh"}' % where)


def out(en, zh):
    return en if zh is None else {'en': en, 'zh': zh}


def E(v):
    return v.get('en') if isinstance(v, dict) else v


def Z(v):
    return v.get('zh') if isinstance(v, dict) else None


def at(t, en, zh):
    """a clause at its second: "at 2.4s ..." / "2.4秒时 ..." (a text that already opens with "at" stays); a Chinese text
    with a "…时，" clause of its own says "…的那一刻，", so the clause never holds two 时 (the engine's ZL15)."""
    if en is not None and re.match(r'^at \d', en):
        return en, zh
    s = fmt(t)
    zo = None
    if zh is not None:
        zo = '%s秒时%s%s' % (s, ' ' if zh.startswith('@') else '', zh)
        if ZL15.search(zo):
            zh = re.sub(r'^([^，。；：\n]{1,24}?)(?<![报及小当同临平顿])时([，、])', r'\1的那一刻\2', zh, count=1)
            zo = '%s秒时%s%s' % (s, ' ' if zh.startswith('@') else '', zh)
    return 'at %ss %s' % (s, en), zo


def timed(v, where):
    if isinstance(v, list) and len(v) in (2, 3) and not isinstance(v[0], (bool, list, dict)) and re.fullmatch(r'\d+(?:\.\d+)?', str(v[0])):
        return at(v[0], *bil(v[1:], where))
    return bil(v, where)


def first_lower(s):
    return s[:1].lower() + s[1:]


# ------------------------------------------------------------------ the library text, fitted to the pair

BODY_NOUNS = ('hand', 'hands', 'fist', 'fists', 'palm', 'palms', 'fingers', 'fingertips', 'knuckles', 'knuckle', 'wrist',
              'wrists', 'forearm', 'forearms', 'arm', 'arms', 'elbow', 'elbows', 'shoulder', 'shoulders', 'head', 'forehead',
              'knee', 'knees', 'shin', 'shins', 'leg', 'legs', 'foot', 'feet', 'heel', 'heels', 'sole', 'instep', 'toes',
              'ball', 'hip', 'hips', 'body', 'torso', 'trunk', 'waist', 'back', 'edge', 'blade', 'point', 'tip', 'stick',
              'sticks', 'staff', 'sword', 'sabre', 'saber', 'dao', 'jian', 'knife', 'dagger', 'spear', 'pole', 'jo',
              'tonfa', 'tonfas', 'sai', 'fan', 'chain', 'sickle', 'nunchaku', 'weapon', 'butt', 'pommel', 'hilt', 'rifle',
              'pistol', 'gun', 'club', 'baton', 'longsword', 'katana', 'scabbard', 'cane', 'rope', 'bottom', 'outer', 'side',
              'thumb', 'index', 'stance', 'guard', 'chest', 'lead', 'rear', 'front', 'whole', 'free', 'other', 'open',
              'closed', 'bent', 'kicking', 'standing', 'striking', 'punching', 'supporting', 'same', 'right', 'left',
              'top', 'upper', 'lower', 'tsuka', 'shaft', 'end', 'hammer', 'ridge', 'bone', 'heads', 'ends', 'grip')
OBJ_NOUNS = set(BODY_NOUNS) | {'ribs', 'jaw', 'chin', 'temple', 'face', 'stomach', 'belly', 'thigh', 'calf', 'neck',
                               'midsection', 'nose', 'collarbone', 'groin', 'cheek', 'eye', 'eyes', 'liver', 'kidney',
                               'shoulders', 'helmet', 'jacket', 'mask', 'chest', 'centre', 'center', 'line'}
OR_PREP = {'through', 'into', 'onto', 'off', 'out', 'up', 'down', 'away', 'back', 'past', 'across', 'over', 'under',
           'along', 'around', 'aside', 'forward', 'in', 'on', 'at', 'to', 'the', 'a', 'an', 'his', 'her', 'its', 'their'}
DETS = ('the', 'a', 'an', 'his', 'her', 'its', 'their')
OTHER_N = r"(?:other |struck |low |bent |bent-over |held |downed |grounded |incoming |charging |same |nearest |second )?" \
          r"(?:opponent|partner|receiver|enemy|uke|target person|struck fighter)"
DOER_N = r"(?:top |bottom |standing |kneeling |)(?:fighter|kicker|striker|puncher|boxer|swordsman|swordswoman|fencer|shooter|" \
         r"practitioner|thrower|wrestler|grappler|wielder|tori|stick fighter|knife fighter|player|user)"
TARGET_NOUN = r"(?:jaw|chin|face|head|temple|nose|ribs|stomach|belly|midsection|body|chest|solar plexus|thigh|knee|shin|calf|" \
              r"leg|legs|arm|arms|forearm|forearms|guard|shoulder|neck|collarbone|groin|liver|side|torso|centre line|" \
              r"center line|line|ankle|sternum|cheek|kidney|back|throat|wrist|hand|hands|blade|sword|staff|stick|weapon)"


PREPS = {'under', 'over', 'into', 'onto', 'through', 'across', 'along', 'around', 'behind', 'between', 'below', 'above',
         'beside', 'inside', 'outside', 'toward', 'towards', 'past', 'at', 'to', 'on', 'in', 'from', 'with', 'against', 'of',
         'while', 'as', 'then', 'and', 'so'}


def verbish(w):
    w = w.lower()
    return len(w) > 3 and w.endswith('s') and not w.endswith('ss') and w not in OBJ_NOUNS


def drop_or(t):
    """one option of every "A or B" in a library sentence: the first."""
    t = re.sub(r'\beither ', '', t, flags=re.I)
    for _ in range(16):
        m = re.search(r'\s+or\s+', t)
        if not m:
            break
        before, after = t[:m.start()], t[m.end():]
        bw = re.findall(r"[\w'@-]+|[,;]", before)
        first, lead = [], None
        for x in reversed(bw):
            lx = x.lower()
            if x in (',', ';') or lx in DETS or lx in PREPS or lx.endswith("'s") or (first and verbish(x)):
                lead = x
                break
            first.append(x)
        n = max(1, min(3, len(first)))
        aw = after.split(' ')
        k = 1 if aw and aw[0].lower() in DETS else 0
        word = aw[k].strip(',;.').lower() if k < len(aw) else ''
        follow = aw[k + 1].strip(',;.').lower() if k + 1 < len(aw) else ''
        to_comma = (verbish(word) and (follow in PREPS or follow in OR_PREP)) or (k == 0 and word in PREPS) or \
            (k == 1 and lead in (',', ';') and len(first) <= 1)
        if lead in (',', ';') and len(first) == 1 and before.rfind(',') > 0 and not re.search(r'[,;]\s*$', before[:before.rfind(',')]):
            before = before[:before.rfind(',')]
        if to_comma:
            cut = re.search(r'[,;]', after)
            t = before + (after[cut.start():] if cut else '')
            continue
        if k:
            n = 4
        i, taken = k, 0
        tail = ''
        while i < len(aw) and taken < n:
            x = aw[i]
            bare = x.strip(',;.').lower()
            if taken and (bare in PREPS or verbish(bare)):
                break
            if bare in PREPS and not taken:
                break
            taken += 1
            i += 1
            if re.search(r'[,;.]$', x):
                tail = x[len(x.rstrip(',;.')):]
                break
        rest = ' '.join(aw[i:])
        t = before + tail + ((' ' + rest) if rest else '')
    return re.sub(r'\s+([,;])', r'\1', re.sub(r'\s{2,}', ' ', t)).strip()


def drop_neg(t):
    """a library sentence with every negated phrase cut (up to its comma): only what happens stays."""
    t = re.sub(r"(?:\s*,)?\s*(?:\b(?:and|but|yet|or)\s+)?\b(?:without|with (?:almost |nearly |barely )?no|not|never|nothing|"
               r"nobody|no|none|cannot|\w+n't)\b[^,;]*", '', t, flags=re.I)
    return re.sub(r'\s+,', ',', re.sub(r',\s*,', ',', t)).strip(' ,')


def drop_simile(t):
    parts = re.split(r',\s+', t)
    keep = [parts[0]] + [p for p in parts[1:] if not SIMILE.search(p)]
    m = SIMILE.search(keep[0])
    if m:
        keep[0] = keep[0][:m.start()].rstrip(' ,')
    return ', '.join(x for x in keep if x)


def name_people(t, doer, other, defence):
    """the library's generic people named: the opponent is `other`, the fighter is `doer`."""
    att, dfd = (other, doer) if defence else (doer, other)
    pairs = ((OTHER_N, other), (DOER_N, doer), (r'attacker', att), (r'defender', dfd))
    for noun, who in pairs:
        t = re.sub(r"\b(?:the|a|an|one|each)\s+%s's\b" % noun, who + "'s", t, flags=re.I)
        t = re.sub(r"\b(?:the|a|an|one|each)\s+%s\b" % noun, who, t, flags=re.I)
    t = re.sub(r"\bthe other(?= \w+(?:ing|s)\b)", other, t)
    t = re.sub(r"(%s)'s (?:%s)\b" % (re.escape(doer), DOER_N), r'\1', t)
    t = re.sub(r"(%s)'s (?:%s)\b" % (re.escape(other), OTHER_N), r'\1', t)
    return t


def subject(t, who, role='move'):
    """the sentence with `who` (or a part of `who`) as its subject, or None when it has none."""
    if t.startswith(who):
        return t
    m = re.match(r'^(?:The|the) ', t)
    if m:
        return who + "'s " + t[m.end():]
    m = re.match(r'^(?:Both|both) (?:of the )?(\w+)', t)
    if m:
        return 'both of %s\'s %s' % (who, t[m.end() - len(m.group(1)):])
    m = re.match(r'^(?:One|one|Each|each|Either|either) (\w+)', t)
    if m:
        noun = m.group(1).lower()
        return who + "'s " + noun + t[m.end():]
    first = re.match(r"^([A-Za-z][\w-]*)", t)
    if first and first.group(1).lower() in BODY_NOUNS:
        return who + "'s " + first_lower(t)
    # an opening phrase ("From a crouch, ...", "As the arm comes in ..."): the first body part becomes the subject's
    m = re.search(r"\bthe ((?:[\w-]+ ){0,2}?)(%s)\b" % '|'.join(sorted((x for x in BODY_NOUNS if x not in ('edge', 'side', 'end',
                  'whole', 'other', 'same', 'right', 'left', 'top', 'lead', 'rear', 'front', 'open', 'free')), key=len, reverse=True)), t)
    if m and role == 'move' and not re.match(r'^(?:A|An|a|an) ', t):
        return t[:m.start()] + who + "'s " + t[m.start() + 4:]
    m = re.match(r'^(?:A|An|a|an) ((?:[\w-]+ ){0,3}?)(%s)\b' % '|'.join(sorted(BODY_NOUNS + ('hook', 'jab', 'punch', 'step', 'kick',
                 'strike', 'cut', 'thrust', 'knee', 'elbow', 'palm', 'chop', 'blow', 'sweep', 'push'), key=len, reverse=True)), t)
    if m:
        return who + "'s " + t[m.end(0) - len(m.group(1)) - len(m.group(2)):]
    if re.search(r'(?:^|[\s,])%s (?:[a-z]+s)\b' % re.escape(who), t):
        return t
    if first and re.fullmatch(r'[a-z]+s', first.group(1).lower()) and first.group(1).lower() not in OBJ_NOUNS:
        return who + ' ' + first_lower(t)
    return None


def unclean(t, who):
    """why a fitted library sentence is no clean prompt text, or None."""
    if not t or len(t.split()) < 3:
        return 'it is empty'
    if re.search(r'\b(?:two|three|four|both|several|all|multiple) (?:opponents|attackers|enemies)\b|\bopponents\b|'
                 r'\beither side\b|\bat either\b', t, re.I):
        return 'it meets more than one opponent'
    if NEG.search(t):
        return 'it keeps a negation ("%s")' % NEG.search(t).group(0)
    if re.search(r'\bor\b', t):
        return 'it keeps an "or" option'
    if re.search(r'@\w+:', t) or SIMILE.search(t) or CREW.search(t):
        return 'it reads as a fragment'
    if who not in t:
        return 'it has no subject'
    return None


def fit_lib(text, doer, other, kind, role, pron=None):
    """(the library sentence fitted to the pair, why it is unclean or None). role: move/contact (the doer acts) or
    reaction (the other answers)."""
    if isinstance(text, list):
        text = text[0] if text else ''
    t = (text or '').strip().rstrip('.')
    if not t:
        return '', 'it is empty'
    t = drop_simile(t)
    t = drop_neg(t)
    t = drop_or(t)
    multi = re.search(r'\b(?:two|three|four|both|several|all|multiple) (?:opponents|attackers|enemies)\b|\bopponents\b', t, re.I)
    t = name_people(t, doer, other, kind in ('defence', 'trap'))
    who = other if role == 'reaction' else doer
    t = pron_fit(t, who, pron)
    s = subject(t, who, role)
    if s is None and role != 'reaction' and t.startswith(other):
        s = t
    if s is None:
        return t, 'it has no subject'
    s = re.sub(r'\s{2,}', ' ', s).strip(' ,')
    if multi:
        return s, 'it meets more than one opponent'
    return s, unclean(s, who)


def aim(text, b, on):
    """the library sentence aimed at the card's target: the first "@b's <part>" becomes "@b's <target>"; with no "@b's",
    the first target after "into", "onto", "at" ... becomes "@b's <target>"."""
    if not on:
        return text
    STOP = r'(?:then|and|as|with|while|from|to|into|at|in|on|below|above|under|behind|over|across)\b'
    m = re.search(re.escape(b) + r"'s ((?:(?!%s)[\w-]+ ?){1,4})" % STOP, text)
    if m:
        tail = ' ' if m.group(1).endswith(' ') else ''
        return text[:m.start(1)] + on + tail + text[m.end(1):]
    if b in text:
        return text
    m = re.search(r"\b(into|onto|at|to|toward|towards|across|against|on) (?:the|a|an) (?:[\w-]+ ){0,2}?%s\b" % TARGET_NOUN, text)
    if m:
        return text[:m.start()] + '%s %s\'s %s' % (m.group(1), b, on) + text[m.end():]
    return text


def zh_name(e):
    nm = (e.get('name') or '').lower()
    if e.get('kind') in GRAPPLE_KINDS:
        # a grip, a throw or a hold is named as one (勾腿, 过胯摔), never by a blow's name ("hook" is no 勾拳 here)
        for rx, z in ZH_GRAPPLE_NAMES:
            if re.search(r'\b(?:%s)' % rx, nm):
                return z or ('足跟锁' if e.get('kind') == 'control' else '勾腿')
        return ZH_KIND.get(e.get('kind'), '动作')
    for rx, z in ZH_NAMES:
        if re.search(r'\b(?:%s)' % rx, nm):
            return z
    return ZH_KIND.get(e.get('kind'), '动作')


def zpart(b, on_zh):
    """"@b 的肋部" / "@b 举起的护架" (a target that has its own 的 takes none)."""
    if not on_zh:
        return b
    return '%s %s' % (b, on_zh) if '的' in on_zh else '%s 的%s' % (b, on_zh)


def zh_blow(a, b, e, on_zh, weapon):
    """a deterministic Chinese clause for a library move; the beat's `contacts` gives the engine the count, and the engine
    names a single blow from the first blow word it finds (撞向 and 砸向 read as a slam), so a palm or a weapon strikes
    打向."""
    name = zh_name(e)
    tgt = zpart(b, on_zh)
    nm = (e.get('name') or '').lower()
    kind = e.get('kind')
    if kind == 'grapple':
        return '%s 一把%s，抓住 %s' % (a, name, tgt)
    if kind == 'control':
        return '%s %s，压住 %s' % (a, name, tgt)
    if kind in NO_BLOW_KINDS:
        return '%s 一记%s，挡开 %s' % (a, name, ('%s 的来势' % b) if not on_zh else tgt)
    if weapon:
        return '%s 一记%s，打向 %s' % (a, name, tgt)      # 砸向 reads as a slam to the engine
    if name == '膝撞':
        return '%s 提膝，一记膝撞撞向 %s' % (a, tgt)
    if kind == 'kick' or name.endswith('踢') or '踢' in name or '蹬' in name or '踹' in name or '腿' in name:
        return '%s 一记%s踢向 %s' % (a, name, tgt)
    if 'elbow' in nm or name == '肘击':
        return '%s 肘击 %s' % (a, tgt)
    if kind == 'throw' or name in ('抱摔', '摔法', '扫腿'):
        return '%s 一个%s，把 %s 摔倒在地' % (a, name, b)
    if kind == 'strike' and re.search(r'fist|punch|jab|cross|hook|uppercut|straight|overhand', nm):
        return '%s 出拳，一记%s打向 %s' % (a, name, tgt)
    return '%s 一记%s，打向 %s' % (a, name, tgt)       # 撞向 reads as a slam to the engine


def lib_zh(e, field):
    z = e.get(field + '_zh')
    if z is None and isinstance(e.get('zh'), dict):
        z = e['zh'].get(field)
    return z


def tags(s):
    return set(TAG.findall(s or ''))


def zh_cause(a, b, e, en, on_zh):
    z = (GRAPPLE_CAUSE_ZH if e.get('kind') in GRAPPLE_KINDS else WORLD_CAUSE_ZH).format(a=a, name=zh_name(e))
    if b in tags(en):
        z += '，落在 %s 上' % zpart(b, on_zh) if on_zh else '，落在 %s 身上' % b
    return z


def zh_react(a, b, e, en, world, short=False):
    if world == 'ground' and e.get('kind') in GRAPPLE_KINDS:
        # pulled, turned or thrown: never 打得 (struck)
        tpl = (GRAPPLE_SHORT if short else (THROW_REACT if e.get('kind') == 'throw' else GRAPPLE_REACT))['zh']
        return tpl.format(a=(' %s ' % a) if a in tags(en) else '', b=b, name=zh_name(e)).replace('  ', ' ')
    tpl = (WORLD_SHORT if short else WORLD_REACT)[world]['zh']
    return tpl.format(a=(' %s ' % a) if a in tags(en) else '', b=b, name=zh_name(e)).replace('  ', ' ')


# a written blow that already shows the receiver's answer (the head snaps, the body folds ...)
REACT = re.compile(r"\b(?:snaps?|snapped|turns?|turned|knock\w*|rock\w*|stumbl\w*|dips?|dipped|fold\w*|jerks?|jerked|reels?|"
                   r"stagger\w*|buckl\w*|sways?|tips?|tipped|sinks?|slides?|thuds?|driven|pushed|jolts?|bounces?|doubles?|"
                   r"lurch\w*|spins?|whips? (?:back|round|sideways)|head goes|lands? (?:on|against) (?:his|her|the) back|"
                   r"falls?|drops?|lifts?|rises|gives?|yelps?|hops?|drifts?|sags?|crumpl\w*|flinch\w*|recoils?)\b", re.I)


def has_reaction(text, b):
    parts = re.split(r'\b(?:and|while|as)\b|,', text, maxsplit=1)
    tail = parts[1] if len(parts) > 1 else ''
    return bool(REACT.search(tail) or re.search(r"(?:and|,) (?:his|her|their|%s's|%s) (?:\w+ )?(?:head|body|chin|guard|weight|"
                                                 r"arm|leg|knee|pad)s? \w+" % (re.escape(b), re.escape(b)), text))


def blade_in(text):
    """a blade enters a body in this text."""
    t = HEIGHT.sub('', re.sub(r'\bacross the body\b', '', text))
    for m in BLADE_IN.finditer(t):
        if BLADE_IN_TAIL.search(t[m.start():]):
            return True
    return False


def pron_fit(t, who, pron):
    """the library's "he / his / him" as the person's own pronoun."""
    p = (pron or {}).get(who)
    if p != 'she':
        return t
    t = re.sub(r'\bhimself\b', 'herself', t)
    t = re.sub(r'\bhe\b', 'she', t)
    t = re.sub(r'\bHe\b', 'She', t)
    return re.sub(r'\b(?:his|him)\b', 'her', t)


def stem(w):
    w = w.lower()
    if len(w) > 4 and w.endswith('ies'):
        return w[:-3] + 'y'
    if len(w) > 3 and re.search(r'(?:s|x|z|ch|sh)es$', w):
        return w[:-2]
    if len(w) > 3 and w.endswith('s') and not w.endswith('ss'):
        return w[:-1]
    return w


HEAD_CUT = {'hung', 'set', 'laid', 'left', 'built', 'made', 'spread', 'nearest', 'next', 'beside', 'near', 'that', 'which',
            'where', 'full', 'by', 'for', 'half'}
# nouns that end like a participle (a bed, a shed, a railing, a landing)
ING_ED_NOUNS = {'bed', 'shed', 'sled', 'ring', 'railing', 'railings', 'landing', 'ceiling', 'building', 'awning', 'opening',
                'string', 'swing', 'wing', 'bedding', 'siding', 'decking', 'scaffolding', 'piling', 'planking', 'matting',
                'panelling', 'paneling', 'fencing', 'flooring', 'tiling', 'washing', 'clothing', 'housing', 'mooring',
                'bollard', 'spring', 'springs', 'king', 'thing', 'things', 'stuffing', 'lighting', 'tubing', 'piping',
                'wiring', 'roofing', 'shelving', 'seating', 'carving', 'painting', 'stairwell', 'shield', 'field'}


def _participle(w):
    return len(w) > 4 and re.search(r'(?:ing|ed)$', w) is not None and w not in ING_ED_NOUNS


def head_noun(en):
    """the thing a mark's words name ("the raw skins hung over the wooden rail" → skins, "the indigo vat nearest the
    walkway" → vat, "the arched doorway" → doorway, "the hospital bed" → bed, "the steel shutter, half raised" →
    shutter), or None."""
    if not isinstance(en, str):
        return None
    head = None
    for w in re.findall(r"[a-z]+", re.split(r'[,;(]', en.lower())[0]):
        if w in DETS:
            continue
        if w in PREPS or w in HEAD_CUT or (head and _participle(w)):
            break
        if not _participle(w):
            head = w
    return head if head and len(head) > 2 and head not in MARK_STOP else None


INTO_ON = ('into', 'onto', 'against', 'through', 'over', 'off')
OBJ_STOP = {'under', 'over', 'into', 'onto', 'through', 'across', 'along', 'around', 'behind', 'between', 'below', 'above',
            'beside', 'inside', 'outside', 'toward', 'towards', 'past', 'at', 'to', 'on', 'in', 'from', 'with', 'against',
            'while', 'as', 'then', 'and', 'so', 'away', 'by', 'near', 'until', 'till', 'before', 'after'}


def into_place(text, thing_stems):
    """the thing a body is driven, thrown or falls into in this text ("stumbles sideways into the raw skins hanging on
    the rail" → skins, "drives @mei back into the car door" → car, "his back hits the van" → van), or None. The thing
    is read up to the next comma or preposition; "his …", "her …", "@x's …" is a body, never the place; a negated clause
    counts nothing."""
    text = text or ''
    hits = [(m.start(), m.group(2)) for m in INTO_PLACE.finditer(text)] + [(m.start(), m.group(1)) for m in BODY_HITS.finditer(text)]
    for start, obj in sorted(hits):
        clause = re.split(r'[,;.:]', text[:start])[-1]
        if NEG.search(clause) or NEG.search(obj):
            continue
        ws = re.findall(r"[\w'@-]+", obj.lower())
        if ws and (ws[0] in ('his', 'her', 'their', 'its', 'my', 'your') or re.match(r"@\w+'s$", ws[0])):
            continue
        for w in ws:
            if w in INTO_ON:
                continue        # "over the rim into the indigo vat": the body goes on into the next thing
            if w in OBJ_STOP:
                break
            if stem(re.sub(r"'s$", '', w)) in thing_stems:
                return w
    return None


def head_blow(c, last, where):
    """1.6.2: True when the shot's counted blow lands on the head: the card's `part`, else the last counted blow's
    target (`on`, `target`), in either language."""
    pe, pz = bil(c['part'], where + '.part') if c.get('part') is not None else last['on']
    if not any(isinstance(x, str) and x.strip() for x in (pe, pz)):
        # no target named on the card: the library move's own contact sentence ("…pop flat onto the nose or forehead")
        ent = last.get('entry') or {}
        pe, pz = ent.get('contact'), None
    return any(head_text(x) for x in (pe, pz) if isinstance(x, str))


def head_text(t):
    """1.6.2: a target text names the head (in English, or in Chinese when it holds Chinese). A list ("the jaw and
    shoulder", "肩膀和下巴") is a head target when one of its parts is."""
    if CJK.search(t):
        for part in re.split(r'[和与及、，,]', t):
            part = part.strip()
            seg = part.split('的')[-1]
            if seg in ZH_PLACE_ON and '的' in part:
                seg = part.rsplit('的', 1)[0].split('的')[-1]      # "头的一侧", "他的头的侧面": the noun before the place
            if seg and HEAD_ZH.search(seg) and not HEAD_NOT_ZH.search(seg):
                return True
        return False
    t = HEAD_EYE_LEVEL.sub(' ', t.strip())
    t = HEAD_LEAD_EN.sub('', t)
    for part in re.split(r'\s*(?:,|\band\b|&|\bor\b)\s*', t):
        part = HEAD_CUT_EN.sub('', part.strip())
        if part and HEAD_EN.search(part) and not HEAD_NOT_EN.search(part):
            return True
    return False


def place_of(spec, bible):
    """the spec's place: inline, or the bible's place named by key (a part of a longer piece)."""
    p = spec.get('place')
    if isinstance(p, dict):
        return p, None
    if isinstance(p, str):
        places = (bible or {}).get('places') if isinstance(bible, dict) else None
        if isinstance(places, dict) and isinstance(places.get(p), dict):
            return places[p], None
        return {}, p
    return {}, None


def name_hits(text):
    """the real people, screen titles and brands in a text (by digest)."""
    hits = []
    ws = list(re.finditer(r'[^\W\d_]+', text))
    low = [m.group(0).lower() for m in ws]
    for i, m in enumerate(ws):
        if CJK.match(m.group(0)):
            continue
        for n in range(1, 5):
            if i + n > len(ws):
                break
            h = hashlib.sha256(' '.join(low[i:i + n]).encode('utf-8')).hexdigest()
            if h in NAME_ANY or (h in NAME_CASED and m.group(0)[0].isupper()):
                hits.append(text[m.start():ws[i + n - 1].end()])
    for run in re.findall('[㐀-鿿·]+', text):
        for n in range(2, 8):
            for i in range(0, len(run) - n + 1):
                if hashlib.sha256(run[i:i + n].encode('utf-8')).hexdigest() in NAME_ZH:
                    hits.append(run[i:i + n])
    return hits


def strings(node, path, skip=()):
    """every string of a node with its path (dialogue and the builder's notes left out)."""
    if isinstance(node, str):
        yield path, node
    elif isinstance(node, dict):
        for k, v in node.items():
            if k in skip or str(k).startswith('_'):
                continue
            for x in strings(v, '%s.%s' % (path, k) if path else str(k), skip):
                yield x
    elif isinstance(node, list):
        for i, v in enumerate(node):
            for x in strings(v, '%s[%d]' % (path, i), skip):
                yield x


def as_text(v):
    """["en", "zh"] as {"en", "zh"} (the engine reads `want`, `props` states and a move's `how` as a text or an object)."""
    if isinstance(v, list) and len(v) == 2 and all(isinstance(x, str) for x in v) and CJK.search(v[1]) and not CJK.search(v[0]):
        return {'en': v[0], 'zh': v[1]}
    return v


# ------------------------------------------------------------------ what the video engine prints for a blow
# The engine (higgsfield-scene-prompt-skill) writes the struck body from `power`: `firm` and `full` give the head-first chain (the
# head, then the shoulders, then the hips), right for the head and the body; `light` and `tap` move only the part hit.
# A clip whose blows are all `tap` closes as pad work. A single blow is named from the first blow word of the beat's `do`,
# English first, then Chinese, in this order (mirrored from the engine): a target word ("手肘") can name it.
ENGINE_NOUN_EN = ((r'\bslap', 'slap'), (r'\bpunch|\bjabs?\b|\bhooks?\b|\buppercut', 'punch'), (r'\bkick', 'kick'),
                  (r'\bheadbutt', 'headbutt'), (r'\belbows? (?:him|her|them|@)', 'elbow'), (r'\bknees? (?:him|her|them|@)', 'knee'),
                  (r'\bshoves?\b', 'shove'), (r'\bslam(?:s|med|ming)?\b|\bdrives? (?:him|her|them|@[\w\-]+) (?:back )?into\b', 'slam'))
ENGINE_NOUN_ZH = ((r'耳光|巴掌|(?<!一)扇(?![子门窗形])', 'slap'), (r'拳', 'punch'), (r'踢|一脚', 'kick'), (r'头撞|头槌|用头撞|用头顶', 'headbutt'),
                  (r'肘', 'elbow'), (r'膝撞', 'knee'), (r'撞向|撞在|撞上|砸向|砸在', 'slam'), (r'推', 'shove'))
# the blow's own noun, from the striking part (the code's name, else the attacker's part in `do`): a palm, a forearm, a
# shoulder or a weapon is a plain "blow"
STRIKE_NOUN = ((r'slap', 'slap'), (r'head ?butt', 'headbutt'), (r'elbow', 'elbow'), (r'knee', 'knee'),
               (r'palm|knife ?hand|spear ?hand|ridge ?hand|chop|shuto|forearm|finger|shoulder|hip|staff|stick|sword|blade|'
                r'cane|baton|spanner|wrench|pipe|club|butt end|pommel', 'blow'),
               (r'kick|sweep|shin|teep|stomp|stamp|heel|sole|instep|foot|feet|boot', 'kick'),
               (r'punch|fist|jab|cross|hook|uppercut|straight|overhand|hammer|knuckle', 'punch'), (r'push|shove', 'shove'))
HEAD_PARTS = re.compile(r'\b(?:face|jaw|chin|cheek|head|temple|nose|mouth|ear|brow|forehead|neck|throat|skull)s?\b', re.I)
TORSO_PARTS = re.compile(r'\b(?:ribs?|body|chest|stomach|belly|midsection|side|solar plexus|liver|kidneys?|back|shoulders?|'
                         r'hips?|waist|sternum|collarbone|gut|torso|trunk|groin)\b', re.I)
LIMB_PARTS = re.compile(r'\b(?:arms?|forearms?|wrists?|hands?|palms?|fingers?|fists?|knuckles|elbows?|guard|legs?|thighs?|'
                        r'knees?|shins?|calf|calves|ankles?|foot|feet|heels?|boots?|toes?|instep)\b', re.I)
HELD = re.compile(r'\b(?:lamps?|torch(?:es)?|lanterns?|box(?:es)?|case|briefcase|bags?|bottles?|glass|cups?|phone|guns?|pistol|'
                  r'rifle|knife|blade|sword|sabre|saber|staff|sticks?|pole|cane|spanner|wrench|pipe|bat|club|chair|tray|plate|'
                  r'book|weapon|shield|baton|crowbar|hammer|axe)\b', re.I)
# a held thing knocked out of the hand: the blow is on the thing, built as a confront beat printed as written
LEAVES = re.compile(r"\b(?:knock\w*\s+(?:\w+\s+){0,3}?(?:out|away|loose|free|flying|spinning)|spins?\s+(?:out|away)|spinning|"
                    r"flies|flying|drops?\s+(?:to|onto|on)|falls?\s+(?:to|onto|on)|clatters?|skids?\s+away|slides?\s+away|"
                    r"out of (?:his|her|their|@\w+'s) (?:hand|hands|grip|fingers))\b", re.I)
PREP_SPLIT = re.compile(r'\s+(?:across|above|below|under|over|on|in|at|with|by|near|behind|beside|against|from|to|between|'
                        r'around|inside|along|before)\s+', re.I)
LEAD_DET = re.compile(r'^(?:the|a|an|his|her|their|its)\s+', re.I)
ZH_LEAD_DET = re.compile(r'^(?:他的|她的|他们的|她们的|它的|他(?=[^的])|她(?=[^的]))')
ZH_ELBOW = re.compile(r'(?:胳膊肘|手肘|肘关节|肘部|肘弯|肘尖|肘)')
ZH_SLAM = (('撞上', '撞到'), ('撞在', '撞到'), ('撞向', '撞到'), ('砸在', '砸到'), ('砸向', '砸到'))   # same meaning, no slam


def target_class(text, things=()):
    """'head', 'torso', 'limb' or 'object' for a target ("arm above the box" is the arm, "the staff across her body" the
    staff, "the side of his jaw" the jaw): the last part word before the first preposition."""
    if not text:
        return None
    head = PREP_SPLIT.split(text, 1)[0]
    best = None
    for rx, cls in ((HEAD_PARTS, 'head'), (TORSO_PARTS, 'torso'), (LIMB_PARTS, 'limb'), (HELD, 'object')):
        for m in rx.finditer(head):
            if best is None or m.start() >= best[0]:
                best = (m.start(), cls)
    for w in things:
        m = re.search(r'\b%ss?\b' % re.escape(w), head, re.I)
        if m and (best is None or m.start() > best[0]):
            best = (m.start(), 'object')
    return best[1] if best else None


def engine_noun(en, zh):
    """(the noun the engine names a single blow with, the word it read)."""
    for rx, n in ENGINE_NOUN_EN:
        m = re.search(rx, en or '', re.I)
        if m:
            return n, m.group(0)
    for rx, n in ENGINE_NOUN_ZH:
        m = re.search(rx, zh or '')
        if m:
            return n, m.group(0)
    return 'blow', ''


def strike_noun(x, a):
    """the blow's noun from its striking part: the code's name, else the attacker's own part in its `do` (after the
    attacker's tag or "her"/"his"), or None."""
    e = x.get('entry') or {}
    text = (e.get('name') or '') if e else ''
    if not text:
        m = re.search(r"(?:%s(?:'s)?|\b(?:her|his|their))\s+((?:[\w-]+\s+){0,3}?(?:%s))\b"
                      % (re.escape(a), '|'.join(sorted({w for rx, _ in STRIKE_NOUN for w in rx.split('|')}, key=len, reverse=True))),
                      x.get('text') or '', re.I)
        text = m.group(1) if m else ''
    if e.get('kind') == 'weapon' or x.get('weapon'):
        return 'blow'
    for rx, n in STRIKE_NOUN:
        if re.search(rx, text, re.I):
            return n
    return None


def engine_fit(built, rows, notes, things):
    """The engine-facing beat for each blow, after the lint (which reads the cards as designed); `_power` keeps the
    designed power wherever the engine gets another one."""
    if built.get('fight') == 'pads':
        return
    for r in rows:
        o, bl = r['beat'], r['blows']
        if o.get('type') != 'hit' or not bl:
            continue
        con = o.get('contact') or {}
        pe = E(con.get('part'))
        if isinstance(con.get('part'), dict):
            con['part'] = {'en': LEAD_DET.sub('', pe), 'zh': ZH_LEAD_DET.sub('', con['part'].get('zh') or '')}
        elif isinstance(pe, str):
            con['part'] = LEAD_DET.sub('', pe)
        cls = target_class(pe or bl[-1]['on'][0], things)
        grappling = built.get('fight') == 'wrestle' or (bl[-1].get('entry') or {}).get('kind') in GRAPPLE_KINDS
        if len(bl) >= 2 and not grappling:      # a throw or a hold ends where it holds (a heel, a waist): no head chain
            if cls in ('limb', 'object'):
                notes.append('NOTE K-PART %s: the last of %d blows lands on %s ("%s"); the engine moves the head first after a '
                             'beat of several blows: end the beat on the head or the body, or give that blow its own beat'
                             % (r['w'], len(bl), 'a held thing' if cls == 'object' else 'a limb', pe))
            continue
        if cls == 'object' and LEAVES.search(E(con.get('end')) or ''):
            # a blow on a held thing that leaves the hand: the thing flies, no body takes the blow
            de, dz = E(o.get('do')), Z(o.get('do'))
            ee, ez = E(con.get('end')), Z(con.get('end'))
            o['type'] = 'confront'
            o['do'] = out('%s; %s' % (de, ee), None if dz is None or ez is None else '%s；%s' % (dz, ez))
            o['_power'] = o.pop('power', None)
            for k in ('contacts', 'contact', 'target'):
                o.pop(k, None)
            notes.append('NOTE K-OBJECT %s: the blow lands on a held thing ("%s") that leaves the hand: built as a confront '
                         'beat, printed as written with the thing\'s flight, so no body takes a head-first chain' % (r['w'], pe))
            continue
        if cls in ('limb', 'object') and o.get('power') in ('firm', 'full') and not grappling:
            o['_power'] = o['power']
            o['power'] = 'light'
            notes.append('NOTE K-PART %s: the blow lands on %s ("%s"): the engine gets power light so the part hit gives '
                         'with it (its %s line moves the head first); the weight stays in the reaction'
                         % (r['w'], 'a held thing' if cls == 'object' else 'a limb', pe, o['_power']))
    hits = [r for r in rows if r['beat'].get('type') == 'hit' and r['blows']]
    taps = [r for r in hits if r['beat'].get('power') == 'tap']
    if taps and not [r for r in hits if r['beat'].get('power') in ('light', 'firm', 'full')]:
        for r in taps:
            r['beat']['_power'] = 'tap'
            r['beat']['power'] = 'light'
        notes.append('NOTE K-TAP %s: every blow of the clip is a tap: the engine would close it as pad work (a drill); its '
                     'taps play as light blows' % ', '.join(r['w'] for r in taps))
    for r in hits:
        o, bl = r['beat'], r['blows']
        if o.get('type') != 'hit' or len(bl) != 1:
            continue
        want = strike_noun(bl[-1], o.get('who'))
        if want is None:
            continue
        de, dz = E(o.get('do')), Z(o.get('do'))
        got, word = engine_noun(de, dz)
        if got == 'blow' or got.startswith(want) or want.startswith(got):
            continue                    # the plain "blow" is never wrong
        if dz is not None and got in ('elbow', 'slam') and not engine_noun(de, '')[1]:
            # the engine read the noun from a target or a hit on the place in Chinese: say that word plainly there
            nz = dz
            if got == 'elbow' and want != 'elbow':
                on_z = bl[-1]['on'][1] or ''
                if ZH_ELBOW.search(on_z) or ZH_ELBOW.search(nz):
                    nz = ZH_ELBOW.sub('臂弯', nz)
            if got == 'slam' and want != 'slam':
                for a_, b_ in ZH_SLAM:
                    nz = nz.replace(a_, b_)
            if nz != dz and engine_noun(de, nz)[0] in (want, 'blow'):
                o['do'] = out(de, nz)
                notes.append('NOTE K-NOUN %s: "%s" in the Chinese do named the blow "%s"; that word is said plainly so the '
                             'engine names it "%s"' % (r['w'], word, got, engine_noun(de, nz)[0]))
                continue
        notes.append('NOTE K-NOUN %s: the engine will name this blow "%s" (from "%s"), the striking part says "%s": name the '
                     'striking part in the en do with the engine\'s word (a punch, a kick, "elbows @b", "knees @b", a slap, a '
                     'shove) or keep that word out of the do' % (r['w'], got, word, want))


# ------------------------------------------------------------------ 1.6.1: the line between the two fighters
# Mirrored from higgsfield-scene-prompt-skill (blocking.py `_card_rel`, `side_for`, `line_side`, `cross`; g40.py
# `axis_check`): the camera keeps one side of the line between the two main people, a side counted from the card's camera
# (+1 its side, -1 the far side), read where both stand in the place and neither walks alone; a set-up within 0.05 m of
# the line has no side (0.3 m for the cut between two shots, B-AXIS); a `cross` beat may stand on either side and flips
# the side after it.

def _xy(v):
    if isinstance(v, (list, tuple)) and len(v) == 2 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v):
        return (float(v[0]), float(v[1]))
    return None


def _sub(p, q):
    return (p[0] - q[0], p[1] - q[1])


def _cross(p, q):
    return p[0] * q[1] - p[1] * q[0]


def _dist(p, q):
    return math.hypot(p[0] - q[0], p[1] - q[1])


def _lerp(p, q, u):
    return (p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u)


def _near_seg(p, a, b):
    d = _sub(b, a)
    L2 = d[0] * d[0] + d[1] * d[1]
    u = 0.0 if L2 < 1e-12 else max(0.0, min(1.0, ((p[0] - a[0]) * d[0] + (p[1] - a[1]) * d[1]) / L2))
    return _lerp(a, b, u)


def _bearing(v):
    """degrees clockwise from the card's view (+y), as the plan counts a facing."""
    return math.degrees(math.atan2(v[0], v[1]))


def _wrap(d):
    return (d + 180.0) % 360.0 - 180.0


def _samples(t0, t1):
    return [t0] if t1 - t0 < 0.02 else [t0, (t0 + t1) / 2.0, t1 - 0.01]


class Line:
    """The plan of the place and where the people stand at each second: the start spots and the moves, a move a straight
    walk between its seconds (the engine's own reading, close enough for the side of a set-up). Each fighter faces the
    other one (a fight's default facing)."""
    WALK = 1.4          # m/s, a move with no `t1`
    TO_PERSON = 0.8     # a move to an @tag stops this far from them
    BESIDE = 0.5        # a move to a long mark stops this far from it
    NUDGE = 0.5         # an entrance starts this far inside its way in
    HFOV = 63.0         # the engine's default lens (degrees across) and its bearing slack: a set-up sees a person
    SLACK = 20.0        # within ±(63/2 + 20) degrees of its facing
    FACE = 60.0         # front or three-quarter: the person's facing within 60 degrees of the line to the lens
    OWN_SPOT = 0.6      # a set-up closer than this to the person stands where the person stands

    def __init__(self, place, blocking, shots=()):
        plan = place.get('plan') if isinstance(place.get('plan'), dict) else {}
        self.card_cam = _xy(plan.get('card_cam')) or (0.0, 0.0)
        cf = plan.get('card_facing')
        self.card_facing = float(cf) if isinstance(cf, (int, float)) and not isinstance(cf, bool) else 0.0
        self.spots = {}
        for k, v in (plan.get('spots') or {}).items():
            if isinstance(v, dict) and _xy(v.get('at')):
                self.spots[k] = _xy(v['at'])
        self.marks = {}         # key: (kind, points, centre)
        for k, m in (plan.get('marks') or {}).items():
            if not isinstance(m, dict):
                continue
            if _xy(m.get('at')):
                p = _xy(m['at'])
                self.marks[k] = ('point', [p], p)
            elif isinstance(m.get('line'), list) and len(m['line']) == 2 and all(_xy(x) for x in m['line']):
                a_, b_ = _xy(m['line'][0]), _xy(m['line'][1])
                self.marks[k] = ('line', [a_, b_], _lerp(a_, b_, 0.5))
            elif isinstance(m.get('box'), list) and len(m['box']) == 2 and all(_xy(x) for x in m['box']):
                a_, b_ = _xy(m['box'][0]), _xy(m['box'][1])
                lo, hi = (min(a_[0], b_[0]), min(a_[1], b_[1])), (max(a_[0], b_[0]), max(a_[1], b_[1]))
                self.marks[k] = ('box', [lo, hi], _lerp(lo, hi, 0.5))
        self.setups, self.facing = {}, {}
        for k, v in (place.get('setups') or {}).items():
            if isinstance(v, dict) and _xy(v.get('at')):
                self.setups[k] = _xy(v['at'])
                f = v.get('facing')
                self.facing[k] = float(f) if isinstance(f, (int, float)) and not isinstance(f, bool) else None
        bk = blocking if isinstance(blocking, dict) else {}
        self.start, self.kf = {}, {}
        for tag, st in (bk.get('start') or {}).items():
            at_ = st.get('at') if isinstance(st, dict) else st      # the engine reads "start": {"@a": "spot"} too
            self.start[tag] = None if (at_ == 'off' or at_ is None) else self.stand(at_, self.card_cam)
        moves = []
        for m in bk.get('moves') or []:
            if not isinstance(m, dict) or not isinstance(m.get('who'), str):
                continue
            t0 = m.get('t0')
            if t0 is None and isinstance(m.get('beat'), int) and not isinstance(m.get('beat'), bool) and 0 <= m['beat'] < len(shots):
                t0 = shots[m['beat']][0]
            if isinstance(t0, (int, float)) and not isinstance(t0, bool):
                moves.append((float(t0), m))
        for t0, mv in sorted(moves, key=lambda x: x[0]):
            who = mv['who']
            last = self.kf.get(who, [])
            if last and t0 < last[-1][1]:
                t0 = last[-1][1]            # a move starts when the one before it ends
            cur = self.at(who, t0)
            enter = mv.get('enter') if not cur['present'] else None
            ref = cur['xy'] if cur['present'] else (self.centre(enter) if isinstance(enter, str) else None)
            if ref is None:
                continue
            to = mv.get('to')
            if isinstance(to, str) and to.startswith('@'):
                o = self.at(to, t0)
                if not o['present']:
                    continue
                v = _sub(ref, o['xy'])
                d = math.hypot(*v)
                p1 = o['xy'] if d < 1e-9 else (o['xy'][0] + v[0] / d * min(self.TO_PERSON, d),
                                                 o['xy'][1] + v[1] / d * min(self.TO_PERSON, d))
            else:
                p1 = self.stand(to, ref)
            if p1 is None:
                continue
            if enter:
                v = _sub(p1, ref)
                d = math.hypot(*v)
                p0 = ref if d < 1e-9 else (ref[0] + v[0] / d * min(self.NUDGE, d / 2.0), ref[1] + v[1] / d * min(self.NUDGE, d / 2.0))
            else:
                p0 = cur['xy']
            t1 = mv.get('t1')
            t1 = float(t1) if isinstance(t1, (int, float)) and not isinstance(t1, bool) and float(t1) > t0 else \
                t0 + max(1.0, _dist(p0, p1) / self.WALK)
            self.kf.setdefault(who, []).append((t0, t1, p0, p1, bool(mv.get('exit'))))
            self.start.setdefault(who, None)

    def stand(self, key, ref):
        if _xy(key):
            return _xy(key)
        if not isinstance(key, str):
            return None
        if key in self.spots:
            return self.spots[key]
        if key in self.marks:
            kind, pts, c = self.marks[key]
            if kind == 'point':
                return c
            if kind == 'line':
                p = _near_seg(ref, pts[0], pts[1])
            else:
                p = (min(max(ref[0], pts[0][0]), pts[1][0]), min(max(ref[1], pts[0][1]), pts[1][1]))
            v = _sub(ref, p)
            d = math.hypot(*v)
            return p if d <= self.BESIDE or d < 1e-9 else (p[0] + v[0] / d * self.BESIDE, p[1] + v[1] / d * self.BESIDE)
        return None

    def centre(self, key):
        """where the engine reads a line_side key: a spot, or a mark's centre."""
        if key in self.spots:
            return self.spots[key]
        if key in self.marks:
            return self.marks[key][2]
        return None

    def at(self, tag, t):
        xy = self.start.get(tag)
        pres, moving = xy is not None, False
        for t0, t1, p0, p1, ex in self.kf.get(tag, []):
            if t < t0:
                break
            if t < t1:
                xy, pres, moving = _lerp(p0, p1, (t - t0) / max(1e-9, t1 - t0)), True, True
                break
            xy, pres = (None, False) if ex else (p1, True)
        return {'xy': xy if pres else None, 'present': bool(pres and xy is not None), 'moving': moving}

    def rel(self, p, a, b, dead=0.05):
        """+1 when p is on the card camera's side of the line a-b, -1 on the far side, 0 on the line (within `dead` m)."""
        d = _sub(b, a)
        L = math.hypot(*d)
        if L < 0.2:
            return 0
        s = _cross(d, _sub(p, a)) / L
        if abs(s) < dead:
            return 0
        ref = self.card_cam
        sr = _cross(d, _sub(ref, a)) / L
        if abs(sr) < 0.3:
            r = math.radians(self.card_facing - 90)
            ref = (self.card_cam[0] + math.sin(r), self.card_cam[1] + math.cos(r))
            sr = _cross(d, _sub(ref, a)) / L
            if abs(sr) < 1e-6:
                sr = 1.0
        return 1 if (s > 0) == (sr > 0) else -1

    def pair(self, a, c, t):
        sa, sc = self.at(a, t), self.at(c, t)
        if not (sa['present'] and sc['present']):
            return None
        return sa, sc

    def sides(self, p, a, c, t0, t1):
        """the sides of the point p over a shot (its cut, its middle, its last instant), samples where one of the two walks
        alone left out, as the engine's B-SIDE reads them."""
        out = []
        for t in _samples(t0, t1):
            pr = self.pair(a, c, t)
            if not pr or pr[0]['moving'] != pr[1]['moving']:
                continue
            s = self.rel(p, pr[0]['xy'], pr[1]['xy'])
            if s:
                out.append(s)
        return out

    def cut_side(self, p, a, c, t):
        """the side of p at a cut, walking or not, with the engine's B-AXIS dead zone (0.3 m)."""
        pr = self.pair(a, c, t)
        return self.rel(p, pr[0]['xy'], pr[1]['xy'], 0.3) if pr else 0

    def raw_side(self, p, a, c, t):
        """the B-AXIS side of a set-up at a cut (0 within 0.3 m of the line)."""
        pr = self.pair(a, c, t)
        if not pr:
            return 0
        pa, pc = pr[0]['xy'], pr[1]['xy']
        d = _sub(pc, pa)
        L = math.hypot(*d)
        cr = _cross(d, _sub(p, pa))
        if L < 0.3 or abs(cr) / L < 0.3:
            return 0
        return 1 if cr > 0 else -1

    def looks_at(self, k, xy):
        f = self.facing.get(k)
        if f is None or xy is None:
            return False
        return abs(_wrap(_bearing(_sub(xy, self.setups[k])) - f)) <= self.HFOV / 2.0 + self.SLACK

    def sees_face(self, k, tag, other, t):
        """set-up k holds the face of `tag` (front or three-quarter, `tag` facing `other`) inside its look."""
        st, so = self.at(tag, t), self.at(other, t)
        if not (st['present'] and so['present']) or not self.looks_at(k, st['xy']):
            return False
        v = _sub(self.setups[k], st['xy'])
        if math.hypot(*v) < 0.05:
            return True
        return abs(_wrap(_bearing(v) - _bearing(_sub(so['xy'], st['xy'])))) <= self.FACE

    def eligible(self, k, who, a, c, t0, t1, side):
        """the engine's eligibility of a set-up for a shot, with the camera on `side`: never across the line of the two,
        the shot's person inside its look and not on its spot."""
        if any(s != side for s in self.sides(self.setups[k], a, c, t0, t1)):
            return False
        if isinstance(who, str):
            st = self.at(who, (t0 + t1) / 2.0)
            if st['present']:
                if _dist(st['xy'], self.setups[k]) < self.OWN_SPOT or not self.looks_at(k, st['xy']):
                    return False
        return True

    def main_t(self, a, c, shots):
        """the second the engine reads the main line at: where the two hold their places longest (still samples of every
        shot, grouped by position), the earliest of that group."""
        groups = {}
        for t0, t1 in shots:
            for t in _samples(t0, t1):
                pr = self.pair(a, c, t)
                if not pr or pr[0]['moving'] or pr[1]['moving']:
                    continue
                key = tuple(round(x, 1) for x in pr[0]['xy'] + pr[1]['xy'])
                groups.setdefault(key, []).append(t)
        if not groups:
            return None
        return max(groups.values(), key=lambda ts: (len(ts), -ts[0]))[0]

    def natural(self, a, c, mt, shots):
        """(the side the engine picks with no line_side, the shots each side serves), mirrored from its `_choose_side`:
        the card's side when a set-up there is eligible and holds each fighter's face; else the side whose set-ups hold
        more faces, then serve more shots, then the card's."""
        keys = [k for k in self.setups if self.facing.get(k) is not None]
        pr = self.pair(a, c, mt)
        served, used = {}, {}
        for s in (1, -1):
            n, u = 0, set()
            for t0, t1, who in shots:
                ok = [k for k in keys if self.eligible(k, who, a, c, t0, t1, s)]
                u.update(ok)
                n += 1 if ok else 0
            served[s], used[s] = n, len(u)
        cnt = {1: 0, -1: 0}
        holds = {1: {a: False, c: False}, -1: {a: False, c: False}}
        for k in keys:
            s = self.rel(self.setups[k], pr[0]['xy'], pr[1]['xy'])
            if s:
                for x, y in ((a, c), (c, a)):
                    if self.sees_face(k, x, y, mt):
                        cnt[s] += 1
                        holds[s][x] = True
        if used[1] and all(holds[1].values()):
            return 1, served
        if not used[1] and not used[-1]:
            return 1, served
        if not used[-1]:
            return 1, served
        if not used[1]:
            return -1, served
        return (-1 if (cnt[-1], served[-1], 0) > (cnt[1], served[1], 1) else 1), served


def turn_motive(r, ln=None, pair=None, thing_stems=()):
    """why crossing the line in this shot reads as motivated (the peak, a fall or a throw, a body driven into the place,
    a whip round, a move that swings the line round by 45 degrees or more), or None."""
    o = r['beat']
    end = E((o.get('contact') or {}).get('end')) or ''
    text = ' '.join(x for x in (E(o.get('do')) or '', end) if x)
    if o.get('peak'):
        return 'the peak'
    if r.get('env_only'):
        return 'the fall or crash into the place'
    if any((x.get('entry') or {}).get('kind') == 'throw' for x in r.get('blows') or []) or FALL.search(end):
        return 'the fall'
    if into_place(end, thing_stems):
        return 'the body driven into the place'
    if TURN_WORDS.search(text):
        return 'the turn'
    if ln is not None and pair:
        p0, p1 = ln.pair(pair[0], pair[1], r['t0']), ln.pair(pair[0], pair[1], max(r['t0'], r['t1'] - 0.01))
        if p0 and p1:
            d0, d1 = _sub(p0[1]['xy'], p0[0]['xy']), _sub(p1[1]['xy'], p1[0]['xy'])
            if math.hypot(*d0) > 0.2 and math.hypot(*d1) > 0.2:
                turn = abs(math.degrees(math.atan2(_cross(d0, d1), d0[0] * d1[0] + d0[1] * d1[1])))
                if turn >= 45.0:
                    return 'the move that swings the line round (%d deg)' % int(round(turn))
    return None


def axis_fit(built, rows, place, notes, span, thing_stems=()):
    """1.6.1: the forced set-ups (a card's `setup`) keep one side of the line between the two fighters.

    The side: the spec's own `line_side`; else, of the sides whose plan set-ups can serve every shot, the one more shots
    want (a forced set-up votes for its side, every other shot for the side the engine itself would pick), pinned with
    `blocking.line_side` so the engine keeps it. A forced set-up across the line from that side, or from the shot before
    at the cut, is dropped (the engine picks one on the kept side), unless the crossing is motivated (the peak, a fall, a
    throw, a crash or a body driven into the place, a whip round, a move that swings the line round): one per 15 s, then
    the shot goes into `blocking.cross` and the side flips after it. A card's `cross: true` always crosses there,
    `cross: false` never."""
    beats = built.get('beats') or []
    forced = [i for i, o in enumerate(beats) if isinstance((o.get('force') or {}).get('setup'), str)]
    asked = [i for i, r in enumerate(rows) if r['card'].get('cross') is True]
    if (not forced and not asked) or not isinstance(place, dict):
        return
    blk_in = built.get('blocking') if isinstance(built.get('blocking'), dict) else {}
    shots = [(r['t0'], r['t1']) for r in rows]
    ln = Line(place, blk_in, shots)
    first = next((o for o in beats if isinstance(o.get('who'), str) and isinstance(o.get('to'), str) and o['who'] != o['to']), None)
    if first is None:
        return
    a, c = first['who'], first['to']
    known = [i for i in forced if beats[i]['force']['setup'] in ln.setups]
    no_at = sorted({beats[i]['force']['setup'] for i in forced if beats[i]['force']['setup'] in (place.get('setups') or {})
                    and beats[i]['force']['setup'] not in ln.setups})
    if no_at:
        notes.append('NOTE K-AXIS: set-up%s %s %s no `at` on the plan: %s side of the line is not read here (the engine '
                     'checks it: B-AXIS, B-SIDE)' % ('s' if len(no_at) > 1 else '', ', '.join(no_at),
                                                    'have' if len(no_at) > 1 else 'has', 'their' if len(no_at) > 1 else 'its'))
    if forced and not known and not asked:
        return          # only the engine's own set-ups (W, K) or set-ups with no place on the plan are forced
    mt = ln.main_t(a, c, shots)
    if mt is None or not ln.setups:
        notes.append('NOTE K-AXIS: the plan gives no positions of %s and %s or no set-ups: the forced set-ups stay as '
                     'written; the engine checks the line (B-AXIS, B-SIDE)' % (a, c))
        return
    pr0 = ln.pair(a, c, mt)
    old_cross = blk_in.get('cross')
    if isinstance(old_cross, bool):
        notes.append('NOTE K-AXIS: blocking.cross is a list of beat indices (0-based); `true` there is read as none')
        old_cross = []
    old = sorted(set(x for x in (old_cross or []) if isinstance(x, int) and not isinstance(x, bool)))
    crosses = set(old) | set(asked)
    never = {i for i, r in enumerate(rows) if r['card'].get('cross') is False}
    budget = max(1, int(float(span) / CROSS_EVERY + 1e-9)) if span else 1
    auto_left = budget - len(crosses)
    # the kept side at 0 s (it flips after each cross)
    own = blk_in.get('line_side') or place.get('line_side')
    K0, pin, why_side = None, False, ''
    if isinstance(own, str) and own and ln.centre(own):
        K0 = ln.rel(ln.centre(own), pr0[0]['xy'], pr0[1]['xy']) or None
    shot3 = [(r['t0'], r['t1'], r['beat'].get('who')) for r in rows]
    nat, served = ln.natural(a, c, mt, shot3)
    if K0 is None:
        votes, flips = {1: 0, -1: 0}, 0
        for i, r in enumerate(rows):
            k = (beats[i].get('force') or {}).get('setup')
            ss = ln.sides(ln.setups[k], a, c, r['t0'], r['t1']) if k in ln.setups else []
            if ss:
                votes[ss[0] * (-1) ** flips] += 1
            else:
                votes[nat] += 1
            flips += 1 if i in crosses else 0
        whole = [s for s in (1, -1) if served[s] == len(rows)]
        if not whole:
            K0 = nat
            notes.append('NOTE K-AXIS: no side of the line of %s and %s has a set-up of the plan for every shot: the '
                         'side the engine would pick is kept, unpinned' % (a, c))
        else:
            K0 = max(whole, key=lambda s: (votes[s], s == nat))
            pin = True
            why_side = 'the side %d of %d shots want (forced set-ups, and the engine\'s own side for the rest)' \
                % (votes[K0], len(rows))
    K, prev, dropped = K0, None, []
    for i, r in enumerate(rows):
        o = beats[i]
        fo = o.get('force') or {}
        k = fo.get('setup')
        is_cross = i in crosses
        if isinstance(k, str) and k in ln.setups:
            p = ln.setups[k]
            ss = ln.sides(p, a, c, r['t0'], r['t1'])
            cs = ln.cut_side(p, a, c, r['t0'])
            across = any(s != K for s in ss) or (cs != 0 and cs != K)
            why_cut = ''
            if not across and prev is not None and prev[0] not in crosses and prev[1] != k:
                s1, s2 = ln.raw_side(ln.setups[prev[1]], a, c, r['t0']), ln.raw_side(p, a, c, r['t0'])
                if s1 and s2 and s1 != s2:
                    across, why_cut = True, ' at the cut from %s' % prev[1]
            if across and not is_cross:
                motive = turn_motive(r, ln, (a, c), thing_stems) if i not in never else None
                if motive and auto_left > 0:
                    crosses.add(i)
                    auto_left -= 1
                    is_cross = True
                    notes.append('NOTE K-AXIS %s: set-up %s stands across the line of %s and %s%s: %s crosses it, '
                                 'blocking.cross [%d] (one deliberate cross per %d s; `cross: false` on the card keeps the side)'
                                 % (r['w'], k, a, c, why_cut, motive, i, int(CROSS_EVERY)))
                else:
                    keep = sorted(x for x in ln.setups if x != k and ln.eligible(x, o.get('who'), a, c, r['t0'], r['t1'], K))
                    del fo['setup']
                    dropped.append(i)
                    notes.append('NOTE K-AXIS %s: set-up %s stands across the line of %s and %s%s (%s): dropped, the engine '
                                 'picks a set-up on the kept side (%s); `cross: true` on the card crosses there instead'
                                 % (r['w'], k, a, c, why_cut,
                                    'the card says `cross: false`' if i in never else
                                    ('no motive to cross' if not motive else 'the crossings of this clip are spent'),
                                    ', '.join(keep) or 'none in the plan'))
                    k = None
        # the next cut is read against this shot's own set-up only when the spec forces it (the engine picks the others
        # on the kept side)
        prev = (i, k) if isinstance(k, str) and k in ln.setups else None
        if is_cross:
            K = -K
    blk = dict(blk_in)
    changed = False
    if pin and not own:
        # a spot or a mark on the kept side where the engine reads it (and at every other still second, where it can),
        # well off the line
        still = [t for t0, t1 in shots for t in _samples(t0, t1)
                 if ln.pair(a, c, t) and not ln.at(a, t)['moving'] and not ln.at(c, t)['moving']]
        pa, pc = pr0[0]['xy'], pr0[1]['xy']
        Ld = max(1e-9, _dist(pa, pc))
        best = None
        for key in list(ln.spots) + list(ln.marks):
            q = ln.centre(key)
            if ln.rel(q, pa, pc) != K0 or min(_dist(q, pa), _dist(q, pc)) < ln.OWN_SPOT:
                continue
            score = sum(1 if ln.rel(q, ln.at(a, t)['xy'], ln.at(c, t)['xy']) == K0 else -1 for t in still)
            off = abs(_cross(_sub(pc, pa), _sub(q, pa))) / Ld
            cand = (off >= 1.0, score, off, key)
            if best is None or cand[:3] > best[:3]:
                best = cand
        if best and best[2] >= 0.3:
            blk['line_side'] = best[3]
            changed = True
            notes.append('NOTE K-AXIS: blocking.line_side "%s": the camera keeps one side of the line of %s and %s, %s'
                         % (best[3], a, c, why_side))
        else:
            notes.append('NOTE K-AXIS: no spot or mark of the plan stands well off the kept side of the line of %s and %s: '
                         'set `blocking.line_side`, or the engine may choose the other side (B-SIDE)' % (a, c))
    new_cross = sorted(crosses)
    if (new_cross != old and new_cross) or isinstance(blk_in.get('cross'), bool):
        blk['cross'] = new_cross
        changed = True
    if changed:
        built['blocking'] = blk


# ------------------------------------------------------------------ build

def build(spec, lib=None, bible=None, acting=None):
    """(the spec with `beats`, fixes, notes). Raises SpecError on a file that does not parse. `acting`: the acting
    skill's Form A for this scene, merged in (merge_acting)."""
    lib = lib or load_library()
    if not isinstance(spec, dict) or not isinstance(spec.get('exchanges'), list) or not spec['exchanges']:
        raise SpecError('the spec needs a list of `exchanges` (the cards)')
    world = spec.get('world', 'ground')
    if world not in WORLDS:
        raise SpecError('`world` is one of %s (got %r)' % (', '.join(WORLDS), world))
    fixes, notes = [], []
    secs_mode = spec.get('seconds', 'anchor')
    if secs_mode not in ('anchor', 'all'):
        raise SpecError('`seconds` is "anchor" (the shot\'s first event at its second, the next as "then") or "all" (got %r)' % secs_mode)
    anchor = secs_mode == 'anchor'
    if isinstance(spec.get('close_word'), str):
        spec['close_word'] = spec['close_word'].strip().lower()     # as the engine reads it
    if spec.get('close_word') is not None and spec['close_word'] not in CLOSE_WORDS:
        raise SpecError('`close_word` is "texie" (the engine writes the size close as 特写, the fight default) or "jinjing" '
                        '(近景, the old word) (got %r)' % (spec['close_word'],))
    pads = bool(spec.get('pads')) or spec.get('fight') == 'pads'

    def fix(code, where, msg):
        fixes.append((code, where, msg))

    advise = rewrite_mode(spec) == 'advise'

    def pref(code, where, msg):
        """a rule of taste: a FIX as shipped; under `rewrite: "advise"` an ADVICE line, and the build goes on."""
        if advise:
            notes.append('ADVICE %s %s: %s' % (code, where, msg))
        else:
            fixes.append((code, where, msg))

    people = spec.get('people') if isinstance(spec.get('people'), dict) else ((bible or {}).get('people') or {})
    pron = {k: (v or {}).get('pronoun') for k, v in people.items() if isinstance(v, dict)}
    marks = []
    place, place_key = place_of(spec, bible)
    for k, m in ((place.get('plan') or {}).get('marks') or {}).items():
        marks += [w for w in re.findall(r'[a-z]+', k.lower()) if len(w) > 2]
        if isinstance(m, dict) and isinstance(m.get('en'), str):
            marks += [w for w in re.findall(r'[a-z]+', m['en'].lower()) if len(w) > 2 and w not in MARK_STOP]
    mark_stems = {stem(w) for w in marks + list(STOCK_THINGS) if w not in MARK_STOP}
    # 1.6.1: the things a body can be driven or fall into (a mark's key, a stock thing, water): stricter than the words
    # an `env` may name, so "back across the walkway" is no hit on the place
    thing_stems = {stem(w) for k in ((place.get('plan') or {}).get('marks') or {}) for w in re.findall(r'[a-z]+', k.lower())
                   if len(w) > 2 and w not in MARK_STOP} | {stem(w) for w in STOCK_THINGS + WATERS}
    for m in ((place.get('plan') or {}).get('marks') or {}).values():
        h = head_noun(m.get('en')) if isinstance(m, dict) else None
        if h:
            thing_stems.add(stem(h))
    beats, t0, rows = [], 0.0, []
    for i, c in enumerate(spec['exchanges']):
        w = 'exchanges[%d]' % i
        if not isinstance(c, dict):
            raise SpecError('%s: a card is an object' % w)
        bad = [k for k in c if k not in CARD_KEYS and not k.startswith('_')]
        if bad:
            raise SpecError('%s: unknown field(s) %s' % (w, ', '.join(bad)))
        if 'cross' in c and not isinstance(c['cross'], bool):
            raise SpecError('%s.cross: true (the camera crosses the line in this shot) or false (never)' % w)
        if acting_only(c):
            # an acting beat in the fight's order: the Form A beat as higgsfield-acting-director-skill built it
            j = c['acting']
            if acting is None:
                raise SpecError('%s: a card with only `acting` takes the beat from higgsfield-acting-director-skill\'s Form A: --acting FILE, '
                                'or "acting": "<form_a.json>" in the cards' % w)
            if not isinstance(j, int) or isinstance(j, bool) or not 0 <= j < len(acting['beats']):
                raise SpecError('%s.acting: the index of a Form A beat (0-%d)' % (w, len(acting['beats']) - 1))
            o = json.loads(json.dumps(acting['beats'][j]))
            o['t'] = c.get('t', o.get('t'))
            if o.get('t') is None:
                raise SpecError('%s: the Form A beat %d has no `t`: give the card its `t`' % (w, j))
            t1 = t0 + float(o['t'])
            beats.append(o)
            rows.append({'w': w, 'i': i, 't0': t0, 't1': t1, 'card': dict(c, t=o['t']), 'blows': [], 'weapon': False, 'blade': False,
                         'grab': False, 'grab_en': [], 'beat': o, 'acting_only': True})
            t0 = t1
            continue
        a, b = c.get('attacker') or c.get('who'), c.get('receiver') or c.get('to')
        typ = c.get('type', 'hit')
        if 't' not in c:
            raise SpecError('%s: give the beat its length `t`' % w)
        t1 = t0 + float(c['t'])
        blows = c.get('blows')
        if blows is None and c.get('code') and typ == 'hit' and not c.get('grab'):
            blows = [{'code': c['code'], 't': c.get('contact'), 'on': c.get('target'), 'do': c.get('do')}]
        blows = blows or []
        codes, clauses_en, clauses_zh, contact_blows, weapon, blade, gun = [], [], [], [], bool(c.get('weapon')), False, False
        events = []                     # the card's timed events (blows, parries, grab steps, hits on the place), designed seconds
        zh_ok = True
        if c.get('open') is not None:
            oe, oz = bil(c['open'], w + '.open')
            clauses_en.append(('; ', oe))
            clauses_zh.append(('；', oz))
            zh_ok = zh_ok and oz is not None
        if c.get('do') is not None and not blows and not c.get('code') and not c.get('grab'):
            # a card with no blow and no grab (a confront, listen or acting card that passes through) keeps its own action
            de_, dz_ = bil(c['do'], w + '.do')
            clauses_en.append(('; ', de_))
            clauses_zh.append(('；', dz_))
            zh_ok = zh_ok and dz_ is not None
        for j, bl in enumerate(blows):
            wb = '%s.blows[%d]' % (w, j)
            badb = [k for k in bl if k not in BLOW_KEYS]
            if badb:
                raise SpecError('%s: unknown field(s) %s' % (wb, ', '.join(badb)))
            entries = []
            for q in [x for x in re.split(r'\s*(?:→|->|,)\s*', bl.get('code') or '') if x.strip()]:
                cc = lib.canon(q)
                if cc is None:
                    fix('K-CODE', wb, 'unknown code "%s": run moves.py list, never invent a code' % q)
                    continue
                codes.append(cc)
                entries.append((cc, lib.entries[cc], lib.style_of[cc]['prefix']))
            if not bl.get('code'):
                codes.append('(no code)')
            who_b = bl.get('by') or a
            other = b if who_b == a else a
            is_w = any(cc.split('-')[-1][:1] == 'W' or pre in WEAPON_STYLES for cc, _, pre in entries) or bool(c.get('weapon'))
            is_blade = any(pre in BLADE_STYLES for _, _, pre in entries)
            is_gun = any(pre in GUN_STYLES for _, _, pre in entries)
            main = entries[-1][1] if entries else {}
            kind = main.get('kind')
            counts = bool(bl['contact']) if 'contact' in bl else (who_b == a and (not entries or kind not in NO_BLOW_KINDS))
            if bl.get('t') is None:
                fix('K-WINDOW', wb, 'a blow needs its contact second `t`')
                continue
            events.append(float(bl['t']))
            on_e, on_z = bil(bl.get('on'), wb + '.on')
            lib_text = bl.get('do') is None
            if not lib_text:
                de, dz = bil(bl['do'], wb + '.do')
            else:
                if not entries:
                    fix('K-CODE', wb, 'a blow with no code needs its `do`')
                    continue
                de, why_not = fit_lib(main.get('move'), who_b, other, kind, 'move', pron)
                de = aim(de, other, on_e)
                if why_not is None and other not in de:
                    de = '%s, %s %s' % (de, 'against' if kind in NO_BLOW_KINDS else 'aimed at',
                                        ("%s's %s" % (other, on_e)) if on_e else other)
                if why_not is None:
                    why_not = unclean(de, who_b)
                if why_not:
                    fix('K-DEFAULT', wb, '%s has no clean library sentence (%s): write the blow\'s `do` (and its `reaction`)'
                        % (entries[-1][0], why_not))
                    continue
                dz = lib_zh(main, 'move')
                if dz is None and (on_z is not None or on_e is None):
                    dz = zh_blow(who_b, other, main, on_z, is_w)
            de, dz = at(bl['t'], de, dz)
            se, sz = bil(bl.get('sep'), wb + '.sep') if bl.get('sep') is not None else ('; ', '；')
            clauses_en.append((se, de))
            clauses_zh.append((sz if sz is not None else '；', dz))
            zh_ok = zh_ok and dz is not None
            if who_b == a or is_blade:
                weapon = weapon or (is_w and who_b == a)
                blade = blade or is_blade
                gun = gun or is_gun
            if counts:
                contact_blows.append({'t': float(bl['t']), 'on': (on_e, on_z), 'entry': main, 'weapon': is_w, 'blade': is_blade,
                                      'w': wb, 'text': de, 'clause': len(clauses_en) - 1, 'reaction': bl.get('reaction'),
                                      'lib': lib_text, 'code': entries[-1][0] if entries else None, 'by': who_b})
            if is_blade:
                # stage combat: a blade meets a blade, a guard, a staff or the knife arm, or strips the hand at `tap`;
                # it never enters a body, whatever the target says
                pw = c.get('power', 'firm')
                if counts:
                    tgt = on_e
                    if tgt is None:
                        m = list(re.finditer(r'\b(?:lands? on|meets?|onto|into|across|at)\b', de))
                        tgt = de[m[-1].end():] if m else de
                    arm_ok = ARM_WORDS.search(tgt) and (WEAPON_ARM.search(tgt) or ARM_DEFENCE.search(de) or
                                                        (pw == 'tap' and HAND_WORDS.search(tgt)))
                    head = re.split(r'\b(?:across|in front of|on|of|over|at|by|near|around|before|under|above|against|with|'
                                    r'along|inside|between|beside|past)\b', tgt)[0]
                    hw = re.findall(r'[a-z]+', head.lower())
                    if hw:
                        meets = bool(GUARD_WORDS.search(hw[-1])) and not TORSO.search(hw[-1])
                    else:
                        gm, bm = GUARD_WORDS.search(tgt), TORSO.search(tgt)
                        meets = bool(gm) and (not bm or gm.start() < bm.start())
                    if not (meets or arm_ok):
                        fix('K-STAGE', wb, 'a blade meets a blade, a guard, a staff or the knife arm, or strips the hand at `tap`; '
                            'it never lands on the body ("%s")' % tgt.strip()[:60])
                if blade_in(de) or (dz and ZH_BLADE_IN.search(dz)):
                    fix('K-STAGE', wb, 'a blade enters a body: it passes in front, stops at the guard or the knife arm, or is stripped')
            if is_gun and GUN_SHOT.search(de):
                fix('K-STAGE', wb, 'a firearm stays a prop: the fight is the control and the disarm, the muzzle past the body')
        # a reaction for every blow before the last: the blow's own `reaction`, else the library's, else a FIX
        for x in contact_blows[:-1]:
            k = x['clause']
            sep_e, txt_e = clauses_en[k]
            sep_z, txt_z = clauses_zh[k]
            if x['reaction'] is not None:
                re_e, re_z = bil(x['reaction'], x['w'] + '.reaction')
            elif not x['lib'] and has_reaction(txt_e, b):
                continue
            elif x['entry']:
                if world == 'ground':
                    re_e, why_not = fit_lib(x['entry'].get('reaction'), a, b, x['entry'].get('kind'), 'reaction', pron)
                    re_e = re.split(r',\s+', re_e)[0] if re_e else re_e
                    if why_not or not re_e:
                        re_e = WORLD_REACT['ground']['en'].format(b=b).split(',')[0]
                else:
                    re_e = WORLD_SHORT[world]['en'].format(b=b)
                re_z = zh_react(a, b, x['entry'], re_e, world, short=True)
                notes.append('NOTE K-REACT %s: the receiver\'s answer to %s comes from the library ("%s"); write the blow\'s '
                             '`reaction` where it matters' % (x['w'], x['code'], re_e))
            else:
                pref('K-REACT', x['w'], 'every blow before the last gets its own reaction: give the blow its `reaction`')
                continue
            clauses_en[k] = (sep_e, '%s, and %s' % (txt_e, first_lower(re_e) if not re_e.startswith('@') else re_e))
            clauses_zh[k] = (sep_z, None if txt_z is None or re_z is None else '%s，%s' % (txt_z, re_z))
            if re_z is None:
                zh_ok = False
        grab = c.get('grab')
        grab_en = []
        if grab:
            for j, g in enumerate(grab):
                if isinstance(g, list) and g and re.fullmatch(r'\d+(?:\.\d+)?', str(g[0])):
                    events.append(float(g[0]))
                ge, gz = timed(g, '%s.grab[%d]' % (w, j))
                clauses_en.append(('; ', ge))
                clauses_zh.append(('；', gz))
                grab_en.append((ge, gz))
                zh_ok = zh_ok and gz is not None
            if not blows:
                codes.append('(no code)')
            if not contact_blows:
                kind = grip_kind(c, [bil(c['open'], w + '.open')[0] if c.get('open') is not None else ''] + [x[0] for x in grab_en])
                if kind not in GRIP_KINDS:
                    raise SpecError('%s.grip: one of %s (got %r)' % (w, ', '.join(GRIP_KINDS), kind))
                ge, gz = grip_line(world, kind)
                clauses_en.append(('; ', ge))
                clauses_zh.append(('；', gz))
        if c.get('env') is not None:
            if isinstance(c['env'], list) and c['env'] and re.fullmatch(r'\d+(?:\.\d+)?', str(c['env'][0])):
                events.append(float(c['env'][0]))
            ee, ez = timed(c['env'], w + '.env')
            named = {stem(x) for x in re.findall(r'[a-z]+', ee.lower())} & mark_stems
            if not named:
                ks = sorted(set(k.lower().replace('_', ' ') for k in ((place.get('plan') or {}).get('marks') or {})))
                hint = ', '.join(ks) or 'none'
                if place_key:
                    hint += '; the place is the bible\'s "%s": run with --bible FILE (or keep bible.json beside the cards)' % place_key
                fix('K-ENV', w + '.env', 'a hit on the place names the thing it hits (a mark of the plan: %s; or a wall, car, door ...)' % hint)
            clauses_en.append(('; ', ee))
            clauses_zh.append(('；', ez))
            zh_ok = zh_ok and ez is not None
        if not blows and not grab and c.get('code'):
            for q in [x for x in re.split(r'\s*(?:→|->|,)\s*', c['code']) if x.strip()]:
                cc = lib.canon(q)
                if cc is None:
                    fix('K-CODE', w, 'unknown code "%s"' % q)
                else:
                    codes.append(cc)
        if anchor:
            # the shot's first timed event keeps its second; each later one says "then" (the cards keep every second)
            seen_t = False
            for k_, (sep_e, txt_e) in enumerate(clauses_en):
                if txt_e and re.match(r'^at \d+(?:\.\d+)?s ', txt_e):
                    if seen_t:
                        clauses_en[k_] = (sep_e, re.sub(r'^at \d+(?:\.\d+)?s ', 'then ', txt_e))
                        sep_z, txt_z = clauses_zh[k_]
                        if txt_z is not None:
                            clauses_zh[k_] = (sep_z, re.sub(r'^\d+(?:\.\d+)?秒时 ?(@?)', lambda m_: '紧接着' + (' @' if m_.group(1) else ''),
                                                            txt_z, count=1))
                    seen_t = True
        do_en = ''.join((sep if n else '') + txt for n, (sep, txt) in enumerate(clauses_en))
        do_zh = ''.join((sep if n else '') + (txt or '') for n, (sep, txt) in enumerate(clauses_zh)) if zh_ok else None
        is_grab = bool(grab) and not contact_blows
        if is_grab and typ == 'hit':
            typ = 'confront'      # the engine prints a confront beat's grip and pulls as written, with no invented blow
        if 'type' not in c and c.get('env') is not None and not blows and not grab and not c.get('code'):
            # 1.6.1: a card that is only a hit on the place (the fall into the vat, the crash through the stall) needs no
            # strike of its own: it builds as `confront`, the hit on the place printed as written
            typ = 'confront'
        o = {'type': typ, 'who': a, 'to': b}
        if typ == 'hit' or is_grab:
            o['with'] = c.get('with', b)
        elif 'with' in c:
            o['with'] = c['with']
        o['t'] = c['t']
        n = len(contact_blows)
        if n:
            o['power'] = c.get('power', 'firm')
            o['contacts'] = n
        elif 'power' in c:
            o['power'] = c['power']
        if c.get('peak'):
            o['peak'] = True
        if do_en:
            o['do'] = out(do_en, do_zh)
        rd = c.get('read', c.get('by'))
        read_t = None
        if rd is not None:
            be, bz = timed(rd, w + '.read')
            if isinstance(rd, list) and rd and re.fullmatch(r'\d+(?:\.\d+)?', str(rd[0])):
                read_t = float(rd[0])
            o['by'] = out(be, bz)        # the read keeps its second: the engine's F-TASK starts `by` with "at Ns"
        if c.get('why') is not None:
            o['why'] = out(*bil(c['why'], w + '.why'))
        if n:
            last = contact_blows[-1]
            e = last['entry']
            pe, pz = bil(c['part'], w + '.part') if c.get('part') is not None else last['on']
            if pe is None:
                fix('K-TARGET', w, 'name the part hit: `target` (or `on` on the blow, `part` on the card)')
            if c.get('body') is not None:
                ce, cz = bil(c['body'], w + '.body')
            else:
                ce, why_not = fit_lib(e.get('contact'), a, b, e.get('kind'), 'contact', pron)
                if why_not:
                    ce = (GRAPPLE_CAUSE_EN if e.get('kind') in GRAPPLE_KINDS else WORLD_CAUSE_EN).format(
                        a=a, name=(e.get('name') or 'blow').split(' (')[0].lower())
                    if unclean(ce, a):
                        ce = '%s drives the blow from the back foot through the hips' % a
                cz = lib_zh(e, 'contact') or zh_cause(a, b, e, ce, pz)
            if c.get('reaction') is not None:
                re_, rz = bil(c['reaction'], w + '.reaction')
            elif last['reaction'] is not None:
                re_, rz = bil(last['reaction'], last['w'] + '.reaction')
            else:
                if world == 'ground':
                    re_, why_not = fit_lib(e.get('reaction'), a, b, e.get('kind'), 'reaction', pron)
                    if why_not:
                        re_ = WORLD_REACT['ground']['en'].format(b=b)
                else:
                    re_ = WORLD_REACT[world]['en'].format(b=b)
                rz = lib_zh(e, 'reaction') or zh_react(a, b, e, re_, world)
            zc = all(x is not None for x in (pz, cz, rz))
            o['contact'] = {'t': last['t'], 'on': b, 'part': out(pe, pz if zc else None), 'cause': out(ce, cz if zc else None),
                            'end': out(re_, rz if zc else None)}
            if n >= 2:
                if c.get('targets') is not None:
                    o['target'] = out(*bil(c['targets'], w + '.targets'))
                else:
                    ons = [x['on'] for x in contact_blows]
                    if all(x[0] for x in ons):
                        te = ', '.join(x[0] for x in ons[:-1]) + ' and ' + ons[-1][0]
                        tz = '、'.join(x[1] for x in ons[:-1]) + '和' + ons[-1][1] if all(x[1] for x in ons) else None
                        o['target'] = out(te, tz)
        fo = dict(c.get('force') or {})
        kicky = any(KICKISH.search((x['entry'].get('name') or '') + ' ' + (x['entry'].get('kind') or '')) for x in contact_blows) or \
            any(x['entry'].get('kind') in ('kick', 'throw') for x in contact_blows) or \
            bool(n and FALL.search(E(o['contact']['end']) or ''))
        env_only = c.get('env') is not None and not contact_blows and not grab
        if 'size' not in fo:
            # 1.6.0: the size follows the beat; `medium` is no longer the default
            last_on = (contact_blows[-1]['on'][0] or '') if n else ''
            if c.get('frame'):
                fo['size'] = c['frame']
            elif kicky or env_only:
                fo['size'] = 'full'
            elif n and (c.get('peak') or o.get('power') == 'full'):
                fo['size'] = 'close'
            elif n and LOW_BODY.search(last_on):
                fo['size'] = 'medium'
            elif n and head_blow(c, contact_blows[-1], w):
                fo['size'] = 'close'      # 1.6.2: a blow to the head plays close (1.6.1: chest), `force.on` the receiver
            elif n or is_grab:
                fo['size'] = 'chest'
        for k in ('angle', 'setup'):
            if c.get(k) is not None:
                fo[k] = c[k]
        if 'angle' not in fo and (n or is_grab) and not kicky:
            # from the side of the blow: the attacker three-quarter, the struck side toward the lens (the engine frames the
            # beat's `who`; `ots` puts the lens over the receiver's shoulder, where a set-up stands there)
            fo['angle'] = 'three_quarter'
        if n and typ == 'hit' and 'on' not in fo and not pads and (c.get('peak') or fo.get('size') in ON_SIZES):
            # 1.6.1: the close shot of a blow frames the face that takes it (the engine frames `who`, the striker,
            # otherwise); written only where the receiver is clear: every counted blow of the shot is the attacker's
            if {x['by'] for x in contact_blows} == {a} and isinstance(b, str) and b.startswith('@') and b != a:
                fo['on'] = b
        o['force'] = fo
        for k in CARRY:
            if k in c:
                o[k] = c[k]
        if codes:
            o['_codes'] = ' → '.join(codes)
        beats.append(o)
        rows.append({'w': w, 'i': i, 't0': t0, 't1': t1, 'card': c, 'blows': contact_blows, 'weapon': weapon, 'blade': blade,
                     'grab': is_grab, 'grab_en': grab_en, 'beat': o, 'events': events, 'read_t': read_t,
                     'kicky': kicky, 'env_only': env_only})
        t0 = t1
    built = {}
    for k, v in spec.items():
        if k == 'exchanges':
            built['beats'] = beats
        elif k == 'stunt':
            if v and not spec.get('pads') and 'fight' not in spec:
                built['fight'] = 'stunt'
        elif k == 'pads':
            if v:
                built['fight'] = 'pads'
        elif k in BUILDER_KEYS:
            continue
        elif k == 'want' and isinstance(v, dict):
            built[k] = {p: as_text(x) for p, x in v.items()}
        elif k in ('end', 'brief'):
            built[k] = as_text(v)
        elif k == 'props' and isinstance(v, dict):
            pr = {}
            for pk, pv in v.items():
                pv = dict(pv) if isinstance(pv, dict) else pv
                if isinstance(pv, dict) and isinstance(pv.get('states'), list):
                    pv['states'] = [[as_text(x) for x in row] if isinstance(row, list) else row for row in pv['states']]
                pr[pk] = pv
            built[k] = pr
        elif k == 'blocking' and isinstance(v, dict) and isinstance(v.get('moves'), list):
            bk = dict(v)
            bk['moves'] = [dict(mv, how=as_text(mv['how'])) if isinstance(mv, dict) and 'how' in mv else mv for mv in v['moves']]
            built[k] = bk
        else:
            built[k] = v
    if 'fight' not in built and spec.get('stunt', True) and not spec.get('pads'):
        built['fight'] = 'stunt'
    if 'regime' not in built:
        built['regime'] = 'handheld'    # 1.6.0: the fight camera is handheld and live in every shot
    if built.get('close_word') is None:     # absent or null: the fight default
        built['close_word'] = CLOSE_WORD    # 1.6.2: the engine (2.4.3) writes the size close as 特写; the cards' own value wins
    # every coded move a grip, a throw, a hold, a defence or footwork: the clip is a wrestling bout (the engine writes
    # grips, pulls and throws, never blows); a spec's own `fight` wins
    kinds = [lib.entries[cc].get('kind') for o in beats for cc in (o.get('_codes') or '').split(' → ') if cc in lib.entries]
    if 'fight' not in spec and built.get('fight') == 'stunt' and kinds and all(k in WRESTLE_KINDS for k in kinds) and \
            any(k in GRAPPLE_KINDS for k in kinds):
        built['fight'] = 'wrestle'
        notes.append('NOTE K-WRESTLE: every coded move is a grip, a throw, a hold, a defence or footwork, so the clip builds '
                     'as `fight: "wrestle"` (grips, pulls and throws; no blows); set `fight` on the cards to choose otherwise')
    lint(spec, rows, fix, notes, built, bible, world, thing_stems, pref=pref)
    things = set()
    for src in (spec.get('things'), (bible or {}).get('things') if isinstance(bible, dict) else None):
        for k, v in (src or {}).items() if isinstance(src, dict) else ():
            things.update(w for w in re.findall(r'[a-z]+', str(k).lower()) if len(w) > 2)
            nm = E((v or {}).get('name')) if isinstance(v, dict) else None
            if isinstance(nm, str):
                things.update(w for w in re.findall(r'[a-z]+', nm.lower()) if len(w) > 2 and w not in MARK_STOP)
    if not fixes:
        engine_fit(built, rows, notes, things)
        if acting is not None:
            merge_acting(built, rows, acting, notes)
        axis_fit(built, rows, place, notes, float(spec['dur']) if spec.get('dur') else sum(float(r['card']['t']) for r in rows),
                 thing_stems)
    return built, fixes, notes


# ------------------------------------------------------------------ fight + acting in one spec

# what the fight owns in a beat it built; every other field of the matching Form A beat (face, leak, lands, listens,
# turn, say, react, and any field higgsfield-acting-director-skill adds) joins the fight beat
FIGHT_OWNED = {'type', 'who', 'to', 'with', 't', 'do', 'by', 'why', 'contact', 'contacts', 'power', 'target', 'force',
               'peak', 'key', 'thing', 'end', '_codes', '_power'}


def acting_only(c):
    """a card that only places a Form A beat in the fight's order: {"acting": j} (and a `t` if it changes)."""
    return isinstance(c, dict) and 'acting' in c and not ({'attacker', 'receiver', 'who', 'to', 'blows', 'code', 'grab', 'open',
                                                            'read', 'by'} & set(c))


def load_acting(path):
    try:
        with open(path, encoding='utf-8') as fh:
            fa = json.load(fh)
    except OSError as e:
        raise SpecError('acting: cannot read %s (%s)' % (path, e.strerror or e))
    except ValueError as e:
        raise SpecError('acting: %s is not JSON (%s)' % (path, str(e).splitlines()[0]))
    if not isinstance(fa, dict) or not isinstance(fa.get('beats'), list):
        raise SpecError('acting: %s is no Form A (an object with "beats", from acting_build.py --form a)' % path)
    return fa


def merge_acting(built, rows, fa, notes):
    """One higgsfield-scene-prompt-skill spec from the fight and the acting: Form A's scene fields win (want, plays, hides, tasks,
    direction, life ...), its props join the fight's by key (Form A's rows win), and each fight card with `"acting": j`
    takes Form A beat j's acting fields where the fight beat has none (the fight keeps do, by, why, the contact, power
    and force). With no card naming a Form A beat and as many Form A beats as cards, card i takes beat i."""
    for k, v in fa.items():
        if k == 'beats':
            continue
        if k == 'props' and isinstance(v, dict):
            built['props'] = dict(built.get('props') or {}, **v)
        else:
            built[k] = v
    mapped = [r for r in rows if not r.get('acting_only') and 'acting' in r['card']]
    if not mapped and not any(r.get('acting_only') for r in rows):
        if len(fa['beats']) == len(rows):
            mapped = [r for r in rows]
            for i, r in enumerate(rows):
                r['card'] = dict(r['card'], acting=i)
        else:
            notes.append('NOTE K-MERGE: Form A has %d beats, the cards %d: give each fight card its Form A beat '
                         '("acting": j); the scene fields are merged' % (len(fa['beats']), len(rows)))
    for r in mapped:
        j = r['card']['acting']
        if not isinstance(j, int) or isinstance(j, bool) or not 0 <= j < len(fa['beats']):
            raise SpecError('%s.acting: the index of a Form A beat (0-%d)' % (r['w'], len(fa['beats']) - 1))
        ab, o = fa['beats'][j], r['beat']
        for k, v in ab.items():
            if k not in FIGHT_OWNED and k not in o:
                o[k] = v
        if ab.get('who') not in (None, o.get('who')):
            notes.append('NOTE K-MERGE %s: Form A beat %d is %s\'s, the fight beat %s\'s' % (r['w'], j, ab.get('who'), o.get('who')))
        if ab.get('t') is not None and abs(float(ab['t']) - float(o.get('t', 0))) > 1e-6:
            notes.append('NOTE K-MERGE %s: Form A beat %d runs %s s, the fight beat %s s: the fight\'s seconds stay'
                         % (r['w'], j, ab['t'], o.get('t')))


def acting_stub(spec, built, rows):
    """higgsfield-acting-director-skill's compact spec for this fight: every beat with its type, people, length, `do`, the read and its
    cause as the fight built them (the acting builder wants a `do` in every beat), and each person's want; the agent adds
    the tasks, the lines, the stops and the reactions, builds Form A, then runs fight_build.py --acting."""
    people = {}
    for who in spec.get('cast') or []:
        w_ = (spec.get('want') or {}).get(who)
        people[who] = {'want': [E(w_), Z(w_)] if isinstance(w_, dict) else w_} if w_ is not None else {}
    beats = []
    for r in rows:
        o, c = r['beat'], r['card']
        if r.get('acting_only'):
            continue
        b = {k: o[k] for k in ('type', 'who', 'to', 'with', 't', 'peak', 'key', 'thing', 'force', 'sfx') if k in o}
        for k in ('do', 'why'):
            if o.get(k) is not None:
                b[k] = [E(o[k]), Z(o[k])] if Z(o[k]) is not None else E(o[k])
        rd = c.get('read', c.get('by'))
        if rd is not None:
            b['by'] = rd
        beats.append(b)
    out_ = {'id': spec.get('id'), 'speech': 'English', 'speech_zh': '英语', 'people': people, 'beats': beats}
    if built.get('props'):
        out_['props'] = built['props']
    return out_


# ------------------------------------------------------------------ the rules

def opener_on(spec):
    """The engine's 1 s service opener (higgsfield-scene-prompt-skill `opener`, at the top or in `blocking`), read as the
    engine reads it: off by default (the first story shot starts at 0 s); `false` in either place keeps it off; `true`
    or an object ({"setup": X}, {"pref": "W"}) in either place turns it on and carves it out of beat 1."""
    sb = spec.get('blocking') if isinstance(spec.get('blocking'), dict) else {}
    if spec.get('opener') is False or sb.get('opener') is False:
        return False
    return any(o is True or isinstance(o, dict) for o in (spec.get('opener'), sb.get('opener')))


def card_events(c):
    """1.6.2: a card's timed events as the cards write them, [(clip second, the field)]: the read, each blow, parry or
    step in `blows` (or the card's `contact`), each grab step, the hit on the place (`env`)."""
    ev = []
    num = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool) or \
        (isinstance(x, str) and re.fullmatch(r'\d+(?:\.\d+)?', x) is not None)
    rd = c.get('read', c.get('by'))
    if isinstance(rd, list) and rd and num(rd[0]):
        ev.append((float(rd[0]), 'the read'))
    if isinstance(c.get('blows'), list):
        for j, bl in enumerate(c['blows']):
            if isinstance(bl, dict) and num(bl.get('t')):
                ev.append((float(bl['t']), 'blows[%d]' % j))
    elif c.get('code') and num(c.get('contact')):
        ev.append((float(c['contact']), 'the contact'))
    for j, g in enumerate(c.get('grab') or []):
        if isinstance(g, list) and g and num(g[0]):
            ev.append((float(g[0]), 'grab[%d]' % j))
    if isinstance(c.get('env'), list) and c['env'] and num(c['env'][0]):
        ev.append((float(c['env'][0]), 'env'))
    return ev


def first_step(spec, r):
    """1.6.2: the first `blocking.moves` row of the shot's people in shot r, as (seconds after its cut, who): a move from
    `t0`, or from the cut of the shot its `beat` names (0-based); a move running through the cut counts from the cut."""
    blk = spec.get('blocking') if isinstance(spec.get('blocking'), dict) else {}
    o = r['beat']
    pair = {x for x in (o.get('who'), o.get('to'), o.get('with')) if isinstance(x, str) and x.startswith('@')}
    best = None
    for m in blk.get('moves') or []:
        if not isinstance(m, dict) or not isinstance(m.get('who'), str) or (pair and m['who'] not in pair):
            continue
        t0 = m.get('t0')
        if not isinstance(t0, (int, float)) or isinstance(t0, bool):
            if m.get('beat') == r.get('i') and isinstance(m.get('beat'), int) and not isinstance(m.get('beat'), bool):
                t0 = r['t0']
            else:
                continue
        t0 = float(t0)
        t1 = m.get('t1')
        t1 = float(t1) if isinstance(t1, (int, float)) and not isinstance(t1, bool) and float(t1) > t0 else t0 + 1.0
        if t0 < r['t0'] - 1e-6:       # a move with no `t1` runs 1 s at least (the builder's own walk, Line)
            if t1 <= r['t0'] + 1e-6:
                continue
            off = 0.0              # still moving at the cut
        elif t0 < r['t1'] - 1e-6:
            off = t0 - r['t0']
        else:
            continue
        if best is None or off < best[0]:
            best = (off, m.get('who'))
    return best


def guard_check(spec, r, notes):
    """1.6.2, CHECK K-GUARD: a fight shot (a blow, a parry, a grab) whose first event, the read, a step of its people
    (`blocking.moves`), a grab step or a blow, comes more than GUARD_MAX after its cut: the guards stand still till then
    (on renders 1-2 s of still guard at the start of shots). A card that is only a hit on the place, or with no timed
    event, is not read."""
    c = r['card']
    if r.get('env_only') or not (c.get('blows') or c.get('grab') or (c.get('code') and r['beat'].get('type') == 'hit')):
        return
    ev = card_events(c)
    st = first_step(spec, r)
    if st is not None:
        ev.append((r['t0'] + st[0], 'a step of %s' % st[1]))
    if not ev:
        return
    t, what = min(ev, key=lambda x: x[0])
    off = t - r['t0']
    if off > GUARD_MAX + 1e-6:
        notes.append('CHECK K-GUARD %s: the shot opens on still guards: its first event (%s at %.1f s) comes %.1f s after '
                     'its cut at %.1f s; open it on footwork by +%.1f s (a step in, a feint, a shuffle: a `blocking.moves` '
                     'row from the cut) or bring the read there; the contact stays 1 s or more after the cut'
                     % (r['w'], what, t, off, r['t0'], GUARD_MAX))


def shot_face(r):
    """1.6.2: whose face shot r holds, as the engine 2.4.2 reads it: `force.on`; else a hit with a counted blow at close
    or tight, the one it lands on; else the beat's own person (`who`)."""
    o = r['beat']
    fo = o.get('force') or {}
    if isinstance(fo.get('on'), str):
        return fo['on']
    if o.get('type') == 'hit' and r.get('blows') and fo.get('size') in ON_SIZES:
        return (o.get('contact') or {}).get('on') or o.get('to')
    return o.get('who')


DRIVE_OBJ = re.compile(r"@\w+(?:'s\s+[\w-]+)?\s+(?:[\w-]+\s+){0,2}?(?:drives?|drove|driving|throws?|threw|thrown|shoves?|"
                       r"shoved|push(?:es|ed)?|slams?|slammed|hurls?|hurled|flings?|flung|knocks?|knocked|sends?|sent|rams?|"
                       r"rammed|pins?|pinned|swings?|swung|whips?|whipped|drags?|dragged|sweeps?|swept|trips?|tripped|"
                       r"drops?|dropped|floors?|floored|fells?|felled|topples?|toppled|launches|launched|spins?|spun)\s+"
                       r"(@\w+)")
# the one who falls or whose body hits the place: "@rui's shoulder thuds against…", "@hamid falls backwards into…"
FALLER = re.compile(r"(@\w+)(?:'s\s+[\w-]+)?\s+(?:[\w-]+\s+){0,3}?(?:falls?|fell|stumbles?|stumbled|staggers?|staggered|"
                    r"reels?|reeled|tumbles?|tumbled|crash(?:es|ed)?|slams?\s+(?:back|down|into|against|onto)|"
                    r"slammed\s+(?:back|down|into|against|onto)|thuds?|thudded|goes\s+down|went\s+down|sprawls?|"
                    r"sprawled|lands?|landed|collapses?|collapsed|sinks?|sank|topples?\s+(?:back|over|into)|"
                    r"toppled\s+(?:back|over|into))\b", re.I)


def afterface_check(rows, notes, spec, bible):
    """1.6.2, CHECK K-AFTERFACE: the fight ends on a fall, a throw or a hit on the place (the last shot with a counted
    contact or a hit on the place is `full`, a kick, a sweep or a throw, a hit on the place, or its reaction a fall) and
    no shot from there on holds that person's face `close` or `tight`. The judges wanted the receiver's face after the
    fall; a 2 s `listen` card close on them measured a face 0.28-0.33 of the frame height (a wide before)."""
    last = None
    for k, r in enumerate(rows):
        if not r.get('acting_only') and (r.get('blows') or r.get('place_hit') or r.get('env_only')):
            last = k
    if last is None:
        return
    r = rows[last]
    o = r['beat']
    end = E((o.get('contact') or {}).get('end')) or ''
    if r.get('env_only') or r.get('place_hit'):
        how = 'a hit on the place'
    elif any((x.get('entry') or {}).get('kind') == 'throw' for x in r.get('blows') or []):
        how = 'a throw'
    elif FALL.search(end):
        how = 'a fall'
    elif r.get('kicky'):
        how = 'a kick, a sweep or a throw'
    elif (o.get('force') or {}).get('size') == 'full':
        how = 'a full shot'
    else:
        return
    person = None
    if r.get('env_only'):
        # the one the hit on the place moves: the object of a drive ("@mei drives @tomas back into the van"), else the
        # first person named ("@hamid falls backwards into the vat")
        env_en = timed(r['card']['env'], r['w'] + '.env')[0] or ''
        people = spec.get('people') if isinstance(spec.get('people'), dict) else ((bible or {}).get('people') or {})
        m = DRIVE_OBJ.search(env_en)
        # the object of a drive ("@dana's round kick drops @rui"); else the one who falls or whose body hits the place
        # ("@rui's shoulder thuds against…", "@hamid falls backwards…"); else the first person named
        f = FALLER.search(env_en)
        tags = ([m.group(1)] if m else []) + ([f.group(1)] if f else []) + TAG.findall(env_en)
        tags = [x for x in tags if not people or x in people]
        person = tags[0] if tags else None
        if person is None:
            prev = [x for x in rows[:last] if x.get('blows')]
            person = (prev[-1]['beat'].get('contact') or {}).get('on') if prev else None
    if person is None:
        person = (o.get('contact') or {}).get('on') or o.get('to')
    if not isinstance(person, str) or not person.startswith('@'):
        return
    for x in rows[last:]:
        if ((x['beat'].get('force') or {}).get('size') in ('close', 'tight')) and shot_face(x) == person:
            return
    notes.append('CHECK K-AFTERFACE %s: the fight ends on %s and no shot after it holds %s\'s face close: add a 2 s `listen` '
                 'card after it, `attacker` %s, `frame` close (the breath, the eyes finding the other): the face after the '
                 'fall' % (r['w'], how, person, person))


def lint(spec, rows, fix, notes, built, bible=None, world='ground', thing_stems=(), pref=None):
    pref = pref or fix          # 1.2.5: the rules of taste (ADVICE under `rewrite: "advise"`)
    multi, falls, env_hits, env_read = False, [], 0, []
    dur = spec.get('dur')
    first = 2.0 if opener_on(spec) else 1.0     # beat 1: 1 s after the cut, or 1 s after the opener's cut
    for i, r in enumerate(rows):
        w, t0, t1, c, o = r['w'], r['t0'], r['t1'], r['card'], r['beat']
        bl = r['blows']
        if r.get('acting_only'):
            continue                    # higgsfield-acting-director-skill lints its own beats
        n = len(bl)
        if not QUICK_TIMES and abs(float(c['t']) - round(float(c['t']))) > 1e-9:
            fix('K-WINDOW', w, 'beats run whole seconds (t %s)' % c['t'])
        lo = t0 + (first if i == 0 else 1.0) - 0.01
        hi = t1 - 1.0 + 0.01
        hi_key = t1 - 1.5 + 0.01
        # the designed seconds (the cards), whatever `do` prints: the events and a read written as text
        en_do = E(o.get('do')) or ''
        secs = sorted(set(r.get('events') or []) | {float(x) for x in SEC_EN.findall(en_do)})
        for s in secs:
            if not lo <= s <= hi:
                pref('K-WINDOW', w, 'an event at %.1f s sits outside %.1f-%.1f s (%s, 1 s before the next cut)'
                    % (s, lo + 0.01, hi - 0.01, "%d s after the clip's start" % first if i == 0 else '1 s after the cut'))
        rt = r.get('read_t')
        if rt is not None and not (t0 - 0.01 <= rt <= (min(secs) if secs else hi) + 0.01):
            pref('K-WINDOW', w, 'the read at %.1f s sits outside its shot before the first event (%.1f-%.1f s)'
                % (rt, t0, min(secs) if secs else hi - 0.01))
        # 1.6.0: a fight shot runs 2-3 s with one or two events
        if not SHOT_MIN - 1e-9 <= float(c['t']) <= SHOT_MAX + 1e-9:
            pref('K-SHOT', w, 'a fight shot runs %d-%d s (t %s): split the exchange into shots, one or two events each'
                % (SHOT_MIN, SHOT_MAX, c['t']))
        if len(r.get('events') or []) > EVENTS_MAX:
            pref('K-EVENTS', w, '%d events in one shot (blows, grab steps, hits on the place; 1-%d): give the next one its own '
                'shot' % (len(r['events']), EVENTS_MAX))
        if n and (o.get('peak') or o.get('power') == 'full') and bl[-1]['t'] > hi_key:
            pref('K-WINDOW', w, 'the %s contact at %.1f s sits after %.1f s (1.5 s before the cut)'
                % ('peak' if o.get('peak') else 'full', bl[-1]['t'], hi_key - 0.01))
        if o.get('type') == 'hit' or r['grab']:
            if o.get('type') == 'hit' and not n:
                fix('K-CONTACTS', w, 'a hit beat with no blow: give it 1-3 blows, or make it a grab (`grab`)')
            if n > EVENTS_MAX:
                pref('K-CONTACTS', w, '%d contacts in one shot (1-%d): split the combination over shots' % (n, EVENTS_MAX))
            for x, y in zip(bl, bl[1:]):
                gap = y['t'] - x['t']
                if not 0.6 - 1e-6 <= gap <= 0.8 + 1e-6:
                    pref('K-TEMPO', w, 'blows at %.1f s and %.1f s are %.1f s apart (0.6-0.8 s)' % (x['t'], y['t'], gap))
            if not o.get('by') or not o.get('why'):
                pref('K-TASK', w, 'a %s beat needs the read before the %s (`read` [t, en, zh]) and its cause (`why`)'
                    % (('grab', 'grip') if r['grab'] else ('hit', 'blow')))
            if n and o['force'].get('size') not in FIGHT_SIZES:
                pref('K-FRAME', w, 'a blow plays %s, never %s' % (', '.join(FIGHT_SIZES), o['force'].get('size')))
            kicky = any(KICKISH.search(x['entry'].get('name') or '') or x['entry'].get('kind') in ('kick', 'throw') for x in bl)
            if n and (kicky or FALL.search(E((o.get('contact') or {}).get('end')) or '')) and o['force'].get('size') != 'full':
                pref('K-FRAME', w, 'a kick, sweep, throw or fall plays `full` (the feet and the floor in frame)')
        if n:
            p = o.get('power')
            if p not in POWERS:
                fix('K-POWER', w, '`power` is one of tap, light, firm, full (got %s)' % p)
            if r['weapon'] and p == 'full':
                fix('K-POWER', w, 'a weapon blow caps at `firm`, the finisher included')
        if r['grab']:
            # the engine reads a hit verb ("throws him", "kicks at") as a blow and invents contacts; a blow word or noun
            # in the grip, the pulls or the read draws a strike
            full = ' '.join(E(x) or '' for x in (o.get('do'), o.get('by'), (o.get('turn') or {}).get('by') if isinstance(o.get('turn'), dict) else None))
            m = ENGINE_HIT_EN.search(full)
            if m:
                pref('K-GRAB', w, 'a grab beat carries the blow "%s", which the engine plays as a strike: write the grip, the push, the pull' % m.group(0))
            own = ' '.join([bil(c['open'], w + '.open')[0] if c.get('open') is not None else '', E(o.get('by')) or ''] +
                           [x[0] or '' for x in r['grab_en']])
            own = GRAB_HOOK.sub('', own)
            m = BLOW_WORDS.search(own)
            if m:
                pref('K-GRAB', w, 'a grab beat carries the blow word "%s": write forearms, hands, a hand behind, the legs' % m.group(0))
            zt = ' '.join([Z(o.get('by')) or ''] + [x[1] or '' for x in r['grab_en']])
            m = ZH_BLOW.search(zt)
            if m:
                pref('K-GRAB', w, 'zh: a grab beat carries the blow word "%s"' % m.group(0))
            for k in ('power', 'contacts', 'contact', 'target'):
                if k in o:
                    fix('K-GRAB', w, 'a grab beat has no `%s`' % k)
        if o.get('peak') and n and not r.get('kicky'):
            if o['force'].get('size') not in PEAK_SIZES:
                pref('K-PEAK', w, 'the peak blow plays close or tight (the face that takes it), never %s' % o['force'].get('size'))
            if c.get('env') is not None or FALL.search(E((o.get('contact') or {}).get('end')) or ''):
                pref('K-PEAK', w, 'the fall or the crash after the peak gets its own shot: end the peak card on the blow and '
                    'its first give, then a card of its own (`env`, `full`)')
        fo_ = o.get('force') or {}
        if fo_.get('still') or (isinstance(fo_.get('move'), str) and fo_['move'] in STILL_MOVES):
            pref('K-CAMERA', w, 'a fight shot is handheld and live: drop `still` and the %s move' % (fo_.get('move') or 'still'))
        multi = multi or n >= 2
        if n and FALL.search(E((o.get('contact') or {}).get('end')) or ''):
            falls.append(w)
        if c.get('env') is not None:
            env_hits += 1
            r['place_hit'] = True
        else:
            # 1.6.1: a fall, a throw or a drive into a thing of the place counts as a hit on the place with no strike of its
            # own (the receiver's answer, or a card's own `do`: a `detail` or `confront` beat of the fall into the vat)
            thing = into_place(E((o.get('contact') or {}).get('end')), thing_stems) or into_place(E(o.get('do')), thing_stems)
            if thing:
                env_hits += 1
                env_read.append('%s (%s)' % (w, thing))
                r['place_hit'] = True
        # 1.6.2: the guards stand still until the shot's first event (K-GUARD)
        guard_check(spec, r, notes)
        if world == 'zero_g':
            txt = ' '.join(E(x) or '' for x in (o.get('do'), (o.get('contact') or {}).get('end'), (o.get('contact') or {}).get('cause')))
            m = GRAVITY.search(txt)
            if m:
                pref('K-WORLD', w, 'zero gravity ("%s"): the bodies drift, turn, push off and grab a hold; write that' % m.group(0))
        # wording, both sides
        for k in ('do', 'by', 'why', 'end'):
            if k in o:
                words(fix, '%s.%s' % (w, k), o[k], pref)
        for k in ('part', 'cause', 'end'):
            if k in (o.get('contact') or {}):
                words(fix, '%s.contact.%s' % (w, k), o['contact'][k], pref)
        if 'target' in o:
            words(fix, w + '.target', o['target'], pref)
    total = sum(float(r['card']['t']) for r in rows)
    if dur is not None and abs(total - float(dur)) > 0.01:
        fix('K-WINDOW', 'exchanges', 'the cards sum to %s s, `dur` is %s' % (fmt(total).rstrip('0').rstrip('.'), dur))
    # 1.6.0: the live handheld camera, the density and the sizes of the whole fight
    fight_rows = [r for r in rows if not r.get('acting_only')]
    if opener_on(spec):
        pref('K-CAMERA', 'opener', 'a fight opens on its first blow, handheld: the opener is a locked wide; drop `opener`')
    if spec.get('regime') not in (None, 'handheld'):
        pref('K-CAMERA', 'regime', 'a fight is shot handheld (got regime %r): drop `regime` or set "handheld"' % spec.get('regime'))
    span = float(dur) if dur else total
    if span > 0:
        cuts = len(rows) - 1 + (1 if opener_on(spec) else 0)
        need = int(math.ceil(CUTS_PER_30 * span / 30.0 - 1e-9))
        if cuts < need:
            pref('K-CUTS', 'exchanges', '%d cuts in %s s; a fight needs %d or more (%d per 30 s): shots of 2-3 s, one or two events each'
                % (cuts, fmt(span).rstrip('0').rstrip('.'), need, CUTS_PER_30))
    if fight_rows:
        sizes = [(r['beat'].get('force') or {}).get('size') for r in fight_rows]
        close_n = sum(1 for x in sizes if x in CLOSE_SIZES)
        if close_n < CLOSE_SHARE * len(fight_rows) - 1e-9:
            pref('K-SIZE', 'exchanges', '%d of %d shots close or tight; at least %d %% (%d): the peak and the blows to the head '
                'close, a `listen` card close on the face after a fall (`chest` no longer counts: in a fight it renders a face '
                'about as small as `medium`)' % (close_n, len(fight_rows), int(CLOSE_SHARE * 100),
                                                 int(math.ceil(CLOSE_SHARE * len(fight_rows) - 1e-9))))
        if sizes.count('wide') > 1:
            pref('K-SIZE', 'exchanges', '%d wide shots: one wide at most, for the place' % sizes.count('wide'))
        prof = [r['w'] for r in fight_rows if (r['beat'].get('force') or {}).get('angle') in PROFILE_ANGLES]
        if len(prof) > 1:
            pref('K-ANGLE', prof[1], 'profile shots in %s: a profile once at most; shoot the blow from its side, over the '
                'attacker\'s shoulder or from the target along the line of the blow (`ots`, `along_arm`, `three_quarter`)'
                % ', '.join(prof))
        for a_, b_ in zip(fight_rows, fight_rows[1:]):
            sa, sb = (a_['beat'].get('force') or {}).get('setup'), (b_['beat'].get('force') or {}).get('setup')
            if sa and sa == sb:
                notes.append('NOTE K-ANGLE %s: the same set-up %s as the shot before; a new point of view each shot' % (b_['w'], sa))
    if fight_rows and not (spec.get('pads') or spec.get('fight') == 'pads'):
        afterface_check(rows, notes, spec, bible)
    if rows:
        r0 = rows[0]
        struggle = bool(spec.get('struggle_only')) or (r0['grab'] and not any(r['blows'] for r in rows))
        if not struggle and (r0['beat'].get('type') != 'hit' or not r0['blows']):
            pref('K-OPEN', r0['w'], 'beat 1 is an attack: a hit card with a blow in its first seconds '
                '(a clip of grabs only says `struggle_only: true`)')
    if falls and not multi:
        pref('K-FALL', falls[0], 'a fall needs a beat with 2 or more contacts (the engine keeps every body on its feet otherwise)')
    people = spec.get('people') if isinstance(spec.get('people'), dict) else ((bible or {}).get('people') or {})
    for who, rec in people.items():
        if is_animal(rec):
            continue            # 1.2.5: an animal has no age rule; the stage rules (K-STAGE) still hold
        m = re.search(r'about (\d+)', str((rec or {}).get('age', '')))
        if not m or int(m.group(1)) < 18:
            fix('K-ADULT', 'people.%s' % who, 'every fighter is an adult, 18 or older: an age "about 30"')
    if any(r['weapon'] for r in rows) and not (spec.get('things') or spec.get('props') or (bible or {}).get('things')):
        fix('K-STAGE', 'things', 'a weapon is a prop: a `things` record and `props` state rows at each change')
    # the rest of what the fight skill writes into the prompt: want, end, brief, the prop states, the moves' `how`
    own = {k: built[k] for k in ('want', 'end', 'brief') if k in built}
    own['props'] = {k: {'states': v['states']} for k, v in (built.get('props') or {}).items() if isinstance(v, dict) and 'states' in v}
    own['blocking'] = {'moves': [{'how': mv['how']} for mv in ((built.get('blocking') or {}).get('moves') or [])
                                 if isinstance(mv, dict) and 'how' in mv]}
    for path, s in strings(own, ''):
        cjk = bool(CJK.search(s))
        rules = ((ZH_NEG, 'a negation'), (ZH_CREW, 'a camera or crew noun'), (ZH_WOUND, 'a wound word')) if cjk else \
            ((NEG, 'a negation'), (CREW, 'a camera or crew noun'), (WOUND, 'a wound word'), (SIMILE, 'a simile'))
        for rx, name in rules:
            m = rx.search(s)
            if m:
                (fix if rx in (WOUND, ZH_WOUND) else pref)('K-STAGE' if rx in (WOUND, ZH_WOUND) else 'K-WORD', path, '%s%s ("%s"): write what is there' % ('zh: ' if cjk else '', name, m.group(0)))
    # real people, screen titles and brands, anywhere in the spec the builder writes
    seen = set()
    for path, s in strings(built, '', skip=('_codes',)):
        for h in name_hits(s):
            if (path, h.lower()) not in seen:
                seen.add((path, h.lower()))
                fix('K-NAME', path, 'a real person, a screen title or a brand ("%s"): describe the look, the style or the thing in plain words' % h)
    fight = spec.get('fight') or ('pads' if spec.get('pads') else ('stunt' if spec.get('stunt', True) else None))
    if dur and fight != 'pads':
        need = int(math.ceil(float(dur) / 15.0 - 1e-9))
        msg = '%d hit%s on the place in %s s; %s needs at least %d (one per 15 s): `env` on a card, naming the thing' \
            % (env_hits, '' if env_hits == 1 else 's', dur, 'a stunt fight' if fight == 'stunt' else 'a fight', need)
        if env_hits < need:
            if fight == 'stunt':
                pref('K-ENV', 'exchanges', msg)
            else:
                notes.append('NOTE K-ENV: ' + msg)
        elif fight == 'stunt' and env_hits < int(2.0 * float(dur) / 15.0):
            notes.append('NOTE K-ENV: %d hits on the place in %s s; the stunt layer aims at two in 15 s' % (env_hits, dur))
    if env_read:
        notes.append('NOTE K-ENV: counted as hits on the place (a body driven, thrown or falling into it, no `env`): %s'
                     % ', '.join(env_read))


def words(fix, where, v, pref=None):
    pref = pref or fix
    en, zh = E(v) or '', Z(v)
    for rx, name in ((NEG, 'a negation'), (SIMILE, 'a simile'), (CREW, 'a camera or crew noun'), (WOUND, 'a wound word'),
                     (FIRST, 'a first-person word')):
        m = rx.search(en)
        if m:
            (fix if rx is WOUND else pref)('K-STAGE' if rx is WOUND else 'K-WORD', where, '%s ("%s"): write what is there' % (name, m.group(0)))
    if zh is not None:
        for rx, name in ((ZH_NEG, 'a negation'), (ZH_SIMILE, 'a simile'), (ZH_CREW, 'a camera or crew noun'), (ZH_WOUND, 'a wound word')):
            m = rx.search(zh)
            if m:
                (fix if rx is ZH_WOUND else pref)('K-STAGE' if rx is ZH_WOUND else 'K-WORD', where, 'zh: %s ("%s")' % (name, m.group(0)))
        if CJK.search(en):
            fix('K-LANG', where, 'Chinese in the en side')
        if not CJK.search(zh):
            fix('K-LANG', where, 'the zh side is not Chinese')
        if sorted(SEC_EN.findall(en), key=float) != sorted(SEC_ZH.findall(zh), key=float):
            fix('K-LANG', where, 'the seconds differ: en %s, zh %s' % (SEC_EN.findall(en), SEC_ZH.findall(zh)))
        if sorted(set(TAG.findall(en))) != sorted(set(TAG.findall(zh))):
            fix('K-LANG', where, 'the @tags differ: en %s, zh %s' % (sorted(set(TAG.findall(en))), sorted(set(TAG.findall(zh)))))
        if re.search(r'@\w+(?=[^\w\s])', zh):
            fix('K-LANG', where, 'an @tag in zh needs a space after it')


# ------------------------------------------------------------------ the command

def find_bible(spec, cards_path, out_path, given):
    cands = []
    if given:
        cands.append(given)
    if isinstance(spec.get('bible'), str):
        cands.append(os.path.join(os.path.dirname(os.path.abspath(cards_path)), spec['bible']))
    base = os.path.dirname(os.path.abspath(cards_path))
    cands.append(os.path.join(base, 'bible.json'))
    if out_path:
        cands.append(os.path.join(os.path.dirname(os.path.abspath(out_path)), 'bible.json'))
    for p in cands:
        if os.path.isfile(p):
            with open(p, encoding='utf-8') as fh:
                return json.load(fh)
    if given:
        raise OSError('no bible at %s' % given)
    return None


def main(argv):
    args = list(argv)
    opts = {}
    for flag in ('--out', '--bible', '--acting', '--acting-stub'):
        if flag in args:
            i = args.index(flag)
            if i + 1 >= len(args):
                print('ERROR: %s needs a file' % flag, file=sys.stderr)
                return 2
            opts[flag] = args[i + 1]
            del args[i:i + 2]
    out_path = opts.get('--out')
    flags = {a for a in args if a.startswith('--')}
    args = [a for a in args if not a.startswith('--')]
    if len(args) != 1 or flags - {'--beats', '--check'}:
        print(__doc__.strip())
        return 2
    try:
        with open(args[0], encoding='utf-8') as fh:
            spec = json.load(fh)
        bible = find_bible(spec, args[0], out_path, opts.get('--bible')) if isinstance(spec, dict) and isinstance(spec.get('place'), str) else None
        acting = None
        ap = opts.get('--acting') or (spec.get('acting') if isinstance(spec, dict) and isinstance(spec.get('acting'), str) else None)
        if ap:
            if not opts.get('--acting'):
                ap = os.path.join(os.path.dirname(os.path.abspath(args[0])), ap)
            acting = load_acting(ap)
        elif isinstance(spec, dict) and isinstance(spec.get('acting'), dict):
            acting = spec['acting']
            if not isinstance(acting.get('beats'), list):
                raise SpecError('acting: an inline Form A is an object with "beats"')
        built, fixes, notes = build(spec, bible=bible, acting=acting)
    except (OSError, ValueError, SpecError, LookupError) as e:
        print('ERROR: %s' % e, file=sys.stderr)
        return 2
    rank = lambda x: 0 if x.startswith('ADVICE') else (1 if x.startswith('CHECK') else 2)
    notes = sorted(notes, key=rank)     # 1.6.2: the advice (CHECK) before the NOTEs; 1.2.5: ADVICE first
    n_adv = sum(1 for x in notes if x.startswith('ADVICE'))
    if n_adv:
        notes.insert(0, 'ADVICE (%d) · the fight is built as designed; each line is a rule of the fight skill the design '
                        'leaves aside (`rewrite: "fix"` makes them stop the build)' % n_adv)
    if fixes:
        print('FIXES (%d)' % len(fixes))
        for code, where, msg in fixes:
            print('FIX %s %s: %s' % (code, where, msg))
        for x in notes:
            print(x)
        return 2
    if opts.get('--acting-stub'):
        stub = acting_stub(spec, built, [{'beat': b, 'card': c} for b, c in zip(built['beats'], spec['exchanges'])
                                         if not acting_only(c)])
        with open(opts['--acting-stub'], 'w', encoding='utf-8') as fh:
            fh.write(json.dumps(stub, ensure_ascii=False, indent=1) + '\n')
        print('wrote %s' % opts['--acting-stub'])
        if not out_path and not flags:
            for x in notes:
                print(x, file=sys.stderr)
            return 0
    if '--check' in flags:
        n = sum(b.get('contacts', 0) for b in built['beats'])
        print('CLEAN · %d beats · %d contacts · fight %s' % (len(built['beats']), n, built.get('fight', 'off')))
        for x in notes:
            print(x)
        return 0
    text = json.dumps(built['beats'] if '--beats' in flags else built, ensure_ascii=False, indent=1)
    if out_path:
        with open(out_path, 'w', encoding='utf-8') as fh:
            fh.write(text + '\n')
        print('wrote %s' % out_path)
    else:
        print(text)
    for x in notes:
        print(x, file=sys.stderr)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
