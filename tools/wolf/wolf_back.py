#!/usr/bin/env python3
"""Enemies that live their own life until they notice BJ, as in the DOS game.

Views: guard, SS, officer, mutant and dog are drawn walking from four sides (the conversion's own pictures; the right side is
the left one mirrored where it has none). An enemy looks where he goes, and turns to BJ each time he takes aim at him.
Not noticed yet = bit 0 of his angle. Guards see BJ only in front of them, very near, or when he shoots (being hit always
wakes them) and take double damage until then; dogs notice him from any side.
Patrols: the DOS map's patrolling enemies walk along its arrows (wolf_wad.py: PATROLS.json) and open doors on their way.
Code: rlvobjs.a picks the picture, rlenemies3.a decides who sees BJ, rlplayer2.a listens for shots, rlmobjects.a and
rlenemies4.a walk the patrols.
Run after wolf_engine.py, wolf_play.py and wolf_cam.py, before mkwall.py."""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'doom2'), os.path.join(HERE, '..', 'heretic')]
import heretic_art as H                                                    # noqa: E402
import mkwall                                                              # noqa: E402
import wolf_data as W                                                      # noqa: E402
from iff import ILBM                                                       # noqa: E402
from wolf_engine import FX, SOURCE, once, save                             # noqa: E402
from wolf_play import now                                                  # noqa: E402

WHO = (('SOLDIER', 'Soldier', 'POSS'), ('SERGEANT', 'Sergeant', 'SPOS'), ('CHAINGUNNER', 'ChainGunner', 'CPOS'),
       ('TROOPER', 'Trooper', 'TROO'), ('DEMON', 'Demon', 'SARG'))
PATHS = os.path.join(os.path.dirname(W.WAD), 'PATROLS.json')
# Doom's, nobody uses them here
FREE = ('FireBall1', 'FireBall7', 'Plasma', 'ManFire', 'SpiFire', 'VileFire') + tuple(f'{p}Walk' for _, p, _ in WHO) + tuple(
    m + k for m in ('BaronOfHell', 'Mancubus', 'Arachnotron', 'PainElemental', 'ArchVile') for k in ('Walk', 'Shoot', 'Hit', 'Die'))
if W.NOCTURNAL:                                                            # ... and no false Hitler
    FREE = ('FireBall2', 'CacoDemonFloat', 'CacoDemonBite', 'CacoDemonHit', 'CacoDemonDie') + FREE
if W.SPEAR:                                                                # ... and none of the old bosses
    FREE += tuple(m + k for m in ('HellKnight', 'Revenant', 'CyberDemon', 'SpiderDemon') for k in ('Walk', 'Shoot', 'Hit', 'Die')) + \
        tuple(m + k for m in ('CacoDemon', 'LostSoul') for k in ('Float', 'Bite', 'Hit', 'Die')) + ('FireBall2',)
VIEWS = (5, 3, 1, 7)                                                       # Doom's numbers: back, left, front, right
NEAR = 96                                                                  # one and a half tiles: they feel him there
HEARD = 90                                                                 # frames a shot stays in the air
FLINCH, DASHES = 30, 80            # bosses: frames a flinch lasts; how often one runs off before he fires back (of 256)
SIGHT = 1200                                                               # how far they see (the DOS game: any distance)
LOOK, LOOK_SEEN = 30, 8                                                    # frames between two looks; for one on the screen
DODGE = 160                                                                # from this distance on they come in zigzag
AWAKE = 1024                                                               # patrols this close to BJ walk
SLOW, FAST = 3, 8                                                          # patrol speeds of guards and dogs, 12 units a second each
STEP = 17                                                                  # frames per picture of a guard on patrol
BJ, BJ_FRAMES = ('inBJRun', 'inBJJump'), 4                                 # wolf_cam.py


def picture(lumps, sprite, frame, view, remap, rl):
    """One frame of a sprite from one side, in the game's colours"""
    flip, want = False, f'{frame}{view}'
    for n in lumps:
        if n.startswith(sprite) and len(n) in (6, 8) and want in (n[4:6], n[6:8]):
            name, flip = n, n[4:6] != want
            break
    else:
        raise SystemExit(f'{sprite}{want} is missing')
    w, h, _, _, px = H.patch_pixels(lumps[name])
    out = [0] * (w * h)
    for (x, y), c in px.items():
        if 0 <= y < h:
            out[y * w + (w - 1 - x if flip else x)] = remap[c]
    return H.ilbm(w, h, out, rl)


def bj_pictures(rl):
    """BJ's victory run and jump: the eight pictures before the knife's in the player's own VSWAP"""
    v, dos = W.VSwap(), W.palette()
    near = [H.nearest_slot(c, rl) for c in dos]
    last = v.bj
    for k in range(2 * BJ_FRAMES):
        px = v.sprite(last + k)
        m = max(max(32 - min(x for x, _ in px), max(x for x, _ in px) - 31), 1)
        out = [0] * (2 * m * 64)
        for (x, y), c in px.items():
            out[y * 2 * m + x - 32 + m] = near[c]
        yield f'WHBJ{k}', H.ilbm(2 * m, 64, out, rl)                       # ('WH': the height above the floor counts)


def pictures():
    w = H.Wad(W.WAD)
    rl = ILBM.read(open(os.path.join(FX, 'HD2/REALITY2/ART/BaseRGBReMap'), 'rb').read()).cmap
    remap = [H.nearest_slot(tuple(w.by['PLAYPAL'][i * 3:i * 3 + 3]), rl) for i in range(256)]
    path = os.path.join(SOURCE, 'ImageList')
    entries = mkwall.parse_list(open(path, 'rb').read().decode('latin-1').replace('\r', ''))
    t, at, out, macs = now('rlimages.i'), 0, [], []
    free = set(FREE)
    for m in re.finditer(r'^\tinMAC\tin(\w+),(\d+)\n', t, re.M):
        n = int(m[2])
        if m[1] in free:
            free.remove(m[1])
        else:
            out += entries[at:at + n]
            macs.append(m[0])
        at += n
    assert at == len(entries) and not free, (at, len(entries), free)

    def add(name, data):
        open(os.path.join(FX, 'HD2/REALITY2/ART/IMAGES', name), 'wb').write(data)
        out.append((name, 'RLART:IMAGES/' + name))
    if not W.SPEAR:
        for name, data in bj_pictures(rl):
            add(name, data)
        macs += [f'\tinMAC\t{n},{BJ_FRAMES}\n' for n in BJ]
    else:
        for name, (four, pics) in W.SPEAR_ART.items():
            for k in range(len(pics)):
                add(f'WX{four}{chr(65 + k)}', picture(w.by, four, chr(65 + k), 1, remap, rl))
            macs.append(f'\tinMAC\tin{name},{len(pics)}\n')
    if W.NOCTURNAL:
        for k, frame in enumerate('ABCD'):
            add(f'WX{frame}', picture(w.by, 'XTRA', frame, 1, remap, rl))
        macs.append('\tinMAC\tinExtra,4\n')
    for _, _, sprite in WHO:
        for frame in 'ABCD':
            for q, view in enumerate(VIEWS):
                add(f'WS{sprite}{frame}{q}', picture(w.by, sprite, frame, view, remap, rl))
    macs.append(f'\tinMAC\tinStand,{16 * len(WHO)}\n')                      # must be the last ones
    assert len(out) <= 256, len(out)
    i, j = t.index('\tinMAC\t'), t.rindex('\tinMAC\t')
    j = t.index('\n', j) + 1
    save('rlimages.i', t[:i] + ''.join(macs) + ''.join(f'in{n}\tequ\tin{"Missile" if W.BIG else "FireBall2"}\n' for n in FREE) + t[j:])
    open(path, 'w', newline='\n').write('; Wolfenstein: built by tools/wolf/wolf_engine.py and wolf_back.py\n' +
                                        ''.join(f'\n{n}\n{p}\n' for n, p in out))
    return len(out)


def states():
    """Standing, walking a patrol and running, all with the pictures from four sides"""
    t = now('objdata3.a')
    walk = lambda k, n: ''.join(f'\tdc.b\t{n}\n\tdc.b\t(inStand+{16 * k + 4 * f + 2})\n' for f in range(4))  # noqa: E731
    for k, (name, pic, _) in enumerate(WHO):
        i = t.index(f'\nmoa{name}_SLEEP\n') + 1
        j = t.index(f'\tdc.w\t<moa{name}_SLEEP\n', i)
        j = t.index('\n', j) + 1
        # rlobjects.a counts on it: patrol state = SLEEP0 + 14, patrol animation = SLEEP + 7
        awake = re.search(rf'<_RLMSEnemySleep,<moa{name}_MOVE,<(\w+)\n', t).group(1)
        t = t[:i] + f'''mos{name}_PATROL
	dc.w	<_RLMSEnemySleep,<moa{name}_MOVE,<{awake}
	dc.w	<_RLMSPatrol
	dc.w	<_RLMSQEnemyTarget
	dc.w	<_RLMSState,<mos{name}_PATROL
moa{name}_SLEEP
	dc.b	60
	dc.b	(inStand+{16 * k + 2})
	dc.b	60
	dc.b	(inStand+{16 * k + 2})
	dc.b	$80
	dc.w	<moa{name}_SLEEP
moa{name}_PATROL
{walk(k, 9 if name == 'DEMON' else STEP)}	dc.b	$80
	dc.w	<moa{name}_PATROL
''' + t[j:]
        i = t.index(f'\nmoa{name}_MOVE\n') + len(name) + 10
        j = t.index('\tdc.b\t$80\n', i)
        n = int(re.match(r'\tdc\.b\t(\d+)', t[i:]).group(1))
        t = t[:i] + walk(k, n) + t[j:]
        assert f'in{pic}Walk' not in t, name
    save('objdata3.a', t)


def patrols():
    """The arrows of each floor: tile (bits 0-11), direction (bits 13-15)"""
    rows = json.load(open(PATHS))
    out = '\n\tpublic\t_Patrols\n\tSECTION\tWOLF_PATROLS,RELOC,BASE=$80000000,RORG=$400000\n_Patrols\n'
    out += ''.join(f'\tdc.w\t<Patrol{min(k, len(rows) - 1):02d}\n' for k in range(31))
    for k, r in enumerate(rows):
        words = [f'${tile | d << 13:04x}' for tile, d in r] + ['$ffff']
        out += f'Patrol{k:02d}\n' + ''.join('\tdc.w\t' + ','.join(words[i:i + 12]) + '\n' for i in range(0, len(words), 12))
    save('objdata2.a', now('objdata2.a').rstrip('\n') + '\n' + out)
    return sum(map(len, rows))


def views():
    # which side of him is it? (angle of the enemy - direction in which we see him), in quarters
    t = once(now('rlvobjs.a'), '\tinclude\trlobjects.i\n', '\tinclude\trlobjects.i\n\tinclude\trlimages.i\n')
    t = once(t, '\n_BOL4500\n', '\n_BOL4500\n\tmove\tr1,#inStand\t\t\t; Has he four Sides?\n\tcmp\tr1\n\tblt\t_BOL4510\n\tnop\n'
                                '\tiwt\tr15,#<_BOLStand\n\tnop\n_BOL4510\n')
    assert '\n;\n;\t>>>   GET IMAGE DIMENSIONS   <<<\n;\n_BOL4500\n' in t
    save('rlvobjs.a', t.rstrip('\n') + f"""
;
;	>>>   ENEMY FROM THE BACK, LEFT, FRONT OR RIGHT? (Wolfenstein)   <<<
;
_BOLStand
	move	r14,r0				; Image# (Front)
	move	r1,#rloAngle
	with	r1
	add	rObj
;	to	r0
	ldw	(r1)
	lsr					; Not noticed yet? Then he looks up soon
	bcc	_BOLStand1
	nop
	with	r1
	add	#(rloStateCount-rloAngle)
	ldb	(r1)
	sub	#{LOOK_SEEN}
	bmi	_BOLStand0
	nop
	ibt	r0,#{LOOK_SEEN}
	stb	(r1)
_BOLStand0
	with	r1
	sub	#(rloStateCount-rloAngle)
_BOLStand1
	ldw	(r1)
	move	r1,(<ViewAngle)
;	with	r0
	sub	r1
	moves	r1,rX				; Where on the Screen? About 11/22/45 Degrees Steps
	bpl	_BOLStand2
	nop
	with	r1
	not
	inc	r1
_BOLStand2
	with	r1
	add	r1
	with	r1				; |X|*2 < Y: about straight ahead
	sub	rY
	bmi	_BOLStand4
	nop
	move	r1,#$1400
	moves	rX,rX
	bpl	_BOLStand3
	nop
	with	r1
	not
	inc	r1
_BOLStand3
	add	r1
_BOLStand4
	move	r1,#$2000			; to the nearest Quarter
	add	r1
	hib
	lsr
	lsr
	lsr
	lsr
	lsr
	lsr
	with	r14
	sub	#2
	add	r14
	iwt	r15,#<_BOL4510
	nop
""")


def notice():
    t = now('rlenemies.i')
    save('rlenemies.i', re.sub(r'^(edSightDistance\t\tequ\t)\d+.*$', rf'\g<1>{SIGHT}\t\t; Enemy -> Target Sighting Distance', t, flags=re.M))
    t = now('rlenemies3.a')
    t = once(t, '\n_RLE3T6800\n', '\n_RLE3T6800\n\tiwt\tr15,#<_RLE3Post\n\tnop\n_RLE3T6810\n')
    i, j = t.index(';>>> Doom II bosssight\n'), t.index(';<<< Doom II bosssight\n')       # everybody sees that far
    t = t[:i] + t[j + len(';<<< Doom II bosssight\n'):]
    t = once(t, '\n_RLE3T7500\n', '\n_RLE3T7500\n\tiwt\tr15,#<_RLE3Dodge\n\tnop\n_RLE3T7510\n')
    save('rlenemies3.a', t.rstrip('\n') + f"""
;
;	* * * * * * *       DOES HE NOTICE THE PLAYER? (Wolfenstein)       * * * * * * *
;
_RLE3Post
	move	r0,#-(rloTObj-rloAngle)
	add	rEnemyData
	to	r2
	ldw	(r0)
	from	r2
	lsr
	bcc	_RLE3Post9			; He knows of him
	nop
	move	r0,#-(rloTObj-rloType)
	add	rEnemyData
	ldb	(r0)
	sub	#otDemon
	beq	_RLE3Post9			; Dogs always do
	nop
	move	r0,(<Noise)			; A Shot?
	moves	r0,r0
	bne	_RLE3Post9
	nop
	from	r2				; In front of him?
	sub	rTAngle
	move	r1,#$4000
	add	r1
	bpl	_RLE3Post9
	nop
	move	r1,#{NEAR}
	moves	r0,rDeltaX			; Very near?
	bpl	_RLE3Post2
	nop
	not
	inc	r0
_RLE3Post2
	cmp	r1
	bge	_RLE3Post8
	nop
	moves	r0,rDeltaY
	bpl	_RLE3Post4
	nop
	not
	inc	r0
_RLE3Post4
	cmp	r1
	blt	_RLE3Post9
	nop
_RLE3Post8
	iwt	r15,#<_RLE3T7800		; He notices nothing
	nop
_RLE3Post9
	with	rTAngle
	bic	#1
	iwt	r15,#<_RLE3T6810
	nop
;
;	>>>   FROM AFAR THEY COME IN ZIGZAG: R0 = DISTANCE, REnemyData = TOBJ+1   <<<
;
_RLE3Dodge
	move	r3,r0
	move	r1,#{DODGE}
	sub	r1
	bmi	_RLE3Dodge9
	nop
	move	r0,#-(rloTObj+1-rloType)	; Guard, SS, Mutant, Dog, Officer
	add	rEnemyData
	ldb	(r0)
	sub	#(otDemon+1)
	bmi	_RLE3Dodge2
	nop
	sub	#(otChainGunner-otDemon-1)
	bne	_RLE3Dodge9
	nop
_RLE3Dodge2
	move	r0,#^RandomTable
	romb
	move	r0,#<RandomNumI
	to	r14
	ldb	(r0)
	move	r0,r14
	inc	r0
	sbk
	getb
	lsr
	bcc	_RLE3Dodge9			; Every other Time
	nop
	move	r1,#$2000
	lsr
	bcc	_RLE3Dodge4
	nop
	with	r1
	not
	inc	r1
_RLE3Dodge4
	move	r2,#-(rloTObj+1-rloAngle)
	with	r2
	add	rEnemyData
	ldw	(r2)
	add	r1
	stw	(r2)
_RLE3Dodge9
	move	r0,r3
	iwt	r15,#<_RLE3T7510
	nop
""")
    # they look more often, and need 0.1 to 0.6 seconds to react instead of 1.3
    t = now('rlmobjects.a')
    t = once(t, '\tmove\trStateCount,#90\t\t\t; StateCount\n', f'\tmove\trStateCount,#{LOOK}\t\t\t; StateCount\n')
    t = once(t, '\n_RLMSEnemyAwake\n', '\n_RLMSEnemyAwake\n\tfrom\trRandomNum\n\tlsr\n\tlsr\n\tlsr\n\tadd\t#6\n\tmove\t(<WakeWait),r0\n')
    t = once(t, '\tmove\trStateCount,#80\t\t\t; StateCount\n', '\tmove\trStateCount,(<WakeWait)\t\t; StateCount\n')
    save('rlmobjects.a', t.rstrip('\n') + f"""
;
;	>>>   ON PATROL: WALK IF THE PLAYER IS NOT TOO FAR AWAY (Wolfenstein)   <<<
;
_RLMSPatrol
	move	r1,#(rloX+2)
	with	r1
	add	rObj
	ldw	(r1)
	move	r2,(<ViewX)
	sub	r2
	bpl	_RLMSPatrol2
	nop
	not
	inc	r0
_RLMSPatrol2
	hib
	sub	#{AWAKE >> 8}
	bpl	_RLMSPatrol9
	nop
	with	r1
	add	#(rloY-rloX)
	ldw	(r1)
	move	r2,(<ViewY)
	sub	r2
	bpl	_RLMSPatrol4
	nop
	not
	inc	r0
_RLMSPatrol4
	hib
	sub	#{AWAKE >> 8}
	bpl	_RLMSPatrol9
	nop
	move	r0,#<(_RLEnemyMovesE-2)		; Move List Full?
	sub	rEnemyMoves
	beq	_RLMSPatrol9
	nop
	from	rObj				; Bit 0: Patrol
	add	#1
	stw	(rEnemyMoves)
	inc	rEnemyMoves
	inc	rEnemyMoves
_RLMSPatrol9
	iwt	r15,#<_RLMSWait
	nop
""")
    t = now('rlplayer2.a')
    save('rlplayer2.a', once(t, '\n_RLP1000\n', f"""
_RLP1000
	move	r0,#<WeaponLight		; Is he shooting?
	ldb	(r0)
	moves	r0,r0
	move	r0,#{HEARD}
	bne	_RLP1040
	nop
	move	r0,(<Noise)
	move	r1,(<(FPSCount+RLGSUSNESXVarsO))
	sub	r1
	dec	r0
	bpl	_RLP1040
	nop
	sub	r0
_RLP1040
	move	(<Noise),r0
"""))
    # twice the damage as long as he has not noticed BJ; now he has
    t = now('rlmobjects3.a')
    save('rlmobjects3.a', once(t, '\n_RLDO2000\n', '''
_RLDO2000
	move	r1,#rloAngle
	with	r1
	add	rTObj
	ldw	(r1)
	lsr
	bcc	_RLDO2100
	nop
	add	r0
	stw	(r1)
	with	r4
	add	r4
_RLDO2100
'''))


SHY = ('Revenant', 'CyberDemon', 'CacoDemon') if W.SPEAR else ('Revenant', 'CyberDemon') if W.NOCTURNAL else ('Revenant',)          # Dr. Schabbs; Giftmacher and Fettgesicht


def moves():
    t = now('objdata3.a')                                                   # they take a few steps after each throw
    for n in map(str.upper, SHY):
        i, j = t.index(f'mos{n}_MOVE\n'), t.index(f'mos{n}_DAMAGE\n')
        s = once(t[i:j], '\tdc.w\t<_RLMSQEnemyMove\n', f'mos{n}_WALK\n\tdc.w\t<_RLMSQEnemyMove\n')
        k = s.index(f'mos{n}_ATTACK\n', s.index(f'mos{n}_WALK'))
        s = s[:k] + once(s[k:], f'\tdc.w\t<_RLMSState,<mos{n}_MOVE\n', f'\tdc.w\t<_RLMSD2Count\n\tdc.b\t50\n\tdc.w\t<_RLMSState,<mos{n}_WALK\n')
        t = t[:i] + s + t[j:]
    save('objdata3.a', t)
    t = now('rle.i')
    save('rle.i', once(t, 'MaxRLMoveEnemies	equ	24', 'MaxRLMoveEnemies	equ	40'))
    t = once(now('rlenemies4.a'), '\tbeq\t_RLEM10000\t\t\t; No More Enemies!\n\tinc\trEnemyMoves\n', '''	beq	_RLEM10000			; No More Enemies!
	inc	rEnemyMoves
	lsr					; On Patrol?
	bcc	_RLEM2300
	nop
	iwt	r15,#<_RLPatrol
	nop
_RLEM2300
''')
    t = once(t, "\tadd\t#rlmodMoveVelocities\n\tmove\t(<ENEnemy),rEnemyMoves\t\t; Save Enemy Movement List Index\n;\n",
             """	add	#rlmodMoveVelocities
	move	(<ENEnemy),rEnemyMoves		; Save Enemy Movement List Index
;
	from	rObj				; Dr. Schabbs keeps his Distance
	add	#rloType
	ldb	(r0)
	move	r1,#otRevenant
	sub	r1
	bne	_RLEM2400
	nop
	iwt	r15,#<_RLESchabbs
	nop
_RLEM2400
""")
    if W.NOCTURNAL:
        t = once(t, '\tmove\tr1,#otRevenant\n\tsub\tr1\n\tbne\t_RLEM2400\n\tnop\n',
                 '\tmove\tr1,#otRevenant\n\tsub\tr1\n\tbeq\t_RLEM2300S\n\tnop\n\tadd\tr1\n\tsub\t#otCyberDemon\n\tbne\t_RLEM2400\n\tnop\n_RLEM2300S\n')
    if W.SPEAR:                                                             # Wilhelm, the Death Knight, the Angel
        t = once(t, '\tmove\tr1,#otRevenant\n\tsub\tr1\n\tbne\t_RLEM2400\n\tnop\n',
                 '\tmove\tr1,#otRevenant\n\tsub\tr1\n\tbeq\t_RLEM2300S\n\tnop\n\tadd\tr1\n\tsub\t#otCyberDemon\n\tbeq\t_RLEM2300S\n\tnop\n'
                 '\tadd\t#otCyberDemon\n\tsub\t#otCacoDemon\n\tbne\t_RLEM2400\n\tnop\n_RLEM2300S\n')
    save('rlenemies4.a', t.rstrip('\n') + f"""
;
;	* * * * * * *       DR. SCHABBS KEEPS HIS DISTANCE (Wolfenstein)       * * * * * * *
;
;	Closer than 4 Tiles: away from the Player; up to 6: sideways
;
_RLESchabbs
	move	r0,#rloTObj			; Out of Sight: to where he saw him
	add	rObj
	ldw	(r0)
	moves	r0,r0
	beq	_RLESchabbs9
	nop
	from	rObj				; Blocked: anywhere else
	add	#rloFlags
	ldw	(r0)
	and	#rlpfEnemyBlocked
	bne	_RLESchabbs9
	nop
	move	r1,#rloTDistance
	from	rObj
	add	r1
	to	r3
	ldw	(r0)
	move	r0,#(6*64)
	from	r3
	sub	r0
	bpl	_RLESchabbs9
	nop
	to	r2
	getb
	inc	r14
	with	r2
	getbh
	move	r1,#rloAngle
	from	rObj
	add	r1
	to	r4
	ldw	(r0)
	move	r0,#(4*64)
	from	r3
	sub	r0
	bmi	_RLESchabbs4
	nop
	move	r1,#$4000			; Left or right? It changes with the Angle
	from	r4
	and	#4
	beq	_RLESchabbs5
	nop
	move	r1,#$c000
	bra	_RLESchabbs5
	nop
_RLESchabbs4
	move	r1,#$8000
_RLESchabbs5
	with	r4
	add	r1
	iwt	r15,#<_RLEM4800
	nop
_RLESchabbs9
	iwt	r15,#<_RLEM2400
	nop
;
;	* * * * * * *       PATROLS (Wolfenstein)       * * * * * * *
;
;	From one Tile's Middle to the next; an Arrow there tells where to go on
;
_RLPatrol
	dec	rObj				; Take the Mark off
	with	rEnemyMoves
	sub	#2
	from	rObj
	stw	(rEnemyMoves)
	with	rEnemyMoves
	add	#2
	move	(<ENEnemy),rEnemyMoves
	move	r0,#^_Patrols
	romb
	from	rObj				; R1, R2 = X, Y
	to	r9
	add	#(rloX+2)
	to	r1
	ldw	(r9)
	with	r9
	add	#(rloY-rloX)
	to	r2
	ldw	(r9)
	move	r0,#rloAngle			; R3 = Angle
	to	r7
	add	rObj
	to	r3
	ldw	(r7)
	move	r0,#rloTDistance		; (his last Tile)
	to	r8
	add	rObj
	from	r1				; R4 = Tile
	lsr
	lsr
	lsr
	lsr
	lsr
	lsr
	move	r4,#63
	and	r4
	move	r4,r0
	iwt	r0,#$0fc0
	and	r2
	or	r4
	move	r4,r0
	from	rObj				; Blocked for a While? Turn around
	add	#rloFlags
	ldw	(r0)
	and	#rlpfEnemyBlocked
	sub	#7
	bne	_RLPatrol2
	nop
	move	r0,#$8000
	with	r3
	add	r0
	from	r3
	stw	(r7)
	bra	_RLPatrol8
	nop
_RLPatrol2
	ldw	(r8)
	sub	r4
	beq	_RLPatrol9			; Same Tile, Middle passed
	nop
	ibt	r0,#63				; R5, R6 = Way past its Middle
	and	r1
	ibt	r5,#32
	to	r5
	sub	r5
	ibt	r0,#63
	and	r2
	ibt	r6,#32
	to	r6
	sub	r6
	from	r3				; Its Middle reached?
	hib
	lsr
	lsr
	lsr
	lsr
	bic	#1
	move	r1,#<_PatrolSigns
	to	r14
	add	r1
	to	r1
	getbs
	from	r5
	mult	r1
	bmi	_RLPatrol9
	inc	r14
	to	r1
	getbs
	from	r6
	mult	r1
	bmi	_RLPatrol9
	nop
	ldw	(r9)				; Yes: exactly there
	sub	r6
	stw	(r9)
	with	r9
	sub	#(rloY-rloX)
	ldw	(r9)
	sub	r5
	stw	(r9)
	move	r1,#<_Patrols			; An Arrow?
	move	r0,(<PatrolLevel)
	add	r0
	to	r14
	add	r1
	getb
	inc	r14
	to	r14
	getbh
	iwt	r2,#$1fff
_RLPatrol4
	getb
	inc	r14
	getbh
	inc	r14
	move	r1,r0
	inc	r0
	beq	_RLPatrol8			; None
	nop
	from	r1
	and	r2
	sub	r4
	bne	_RLPatrol4
	nop
	iwt	r0,#$e000
	and	r1
	to	r3
	or	#1
	from	r3
	stw	(r7)
_RLPatrol8
	from	r4
	stw	(r8)
_RLPatrol9
	from	rObj
	add	#rloType
	ldb	(r0)
	sub	#otDemon
	iwt	r2,#<_RLMV{SLOW}
	bne	_RLPatrol10
	nop
	iwt	r2,#<_RLMV{FAST}
_RLPatrol10
	move	r4,r3
	iwt	r15,#<_RLEM4800
	nop
""")
    t = now('objdata2.a')
    signs = ((1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1))
    save('objdata2.a', once(t, '\n_Patrols\n', '\n_PatrolSigns\t\t\t\t\t; X, Y of the eight Directions\n' +
                            ''.join(f'\tdc.b\t{x},{y}\n' for x, y in signs) + '_Patrols\n').replace(
                                '\tpublic\t_Patrols\n', '\tpublic\t_Patrols\n\tpublic\t_PatrolSigns\n'))
    t = now('rlenemies7.a')
    save('rlenemies7.a', t.rstrip('\n') + '\n' + ''.join(f'_RLMV{n}\n\tmvMAC\t{n}\n\tmvMAC\t{n}\n' for n in (SLOW, FAST) if f'\n_RLMV{n}\n' not in t))


BOSSES = ('HellKnight', 'Revenant', 'CyberDemon', 'SpiderDemon', 'CacoDemon')     # Hans, Schabbs, Hitler twice, false Hitler


def bosses():
    """The DOS game's bosses never flinch, the engine's could be held in place with a gatling gun. A way in between: one
    flinch, then nothing stops him until he has fired back; now and then he first runs off to one side. On the easiest
    skill he can still be held in place, on the hardest one he never flinches."""
    t = now('objdata2.a')
    hard = ''
    for name in BOSSES:                                                     # a second set of data: he can't flinch
        i = t.index(f'\nmod{name}\n') + 1
        rows = t[i:].split('\n')
        rows = rows[:next(k for k, r in enumerate(rows) if k and not r.startswith('\tdc.'))]
        assert rows[5].startswith('\tdc.b\t'), rows[5]
        hard += '\n'.join([rows[0] + 'Hard', *rows[1:5], '\tdc.b\t0', *rows[6:]]) + '\n'
    save('objdata2.a', once(t, '\tSECTION\tWOLF_PATROLS', ';\n;\t>>>   BOSSES WHO CANNOT FLINCH FOR A MOMENT (Wolfenstein)   <<<\n;\n' + hard + '\n\tSECTION\tWOLF_PATROLS'))
    t = now('objdata3.a')
    for name in BOSSES:
        n, m = name.upper(), f'mos{name.upper()}'
        t = once(t, f'\n{m}_AWAKE\n', f'\n{m}_AWAKE\n\tdc.w\t<_RLMSBossSoft,<mod{name},<mod{name}Hard\n')
        i = t.index(f'\n{m}_ATTACK\n')                                     # after his own shots he may run off as well
        j = t.index(f'\nmoa{n}_ATTACK\n', i)
        t = t[:i] + once(t[i:j].replace('\tdc.w\t<_RLMSQEnemyTarget\n', ''), '\tdc.w\t<_RLMSWait\n',
                         f'\tdc.w\t<_RLMSWait\n\tdc.w\t<_RLMSQEnemyTarget\n\tdc.w\t<_RLMSBossNext,<{m}_MOVE,<{m}_DASH\n') + t[j:]
        i = t.index(f'\n{m}_DAMAGE\n')
        old = f'\tdc.w\t<_RLMSWait\n\tdc.w\t<_RLMSState,<{m}_MOVE\n'
        assert 0 < t.index(old, i) - i < 150, name
        after = f'\tdc.w\t<_RLMSD2Count\n\tdc.b\t50\n\tdc.w\t<_RLMSState,<{m}_WALK\n' if name in SHY else f'\tdc.w\t<_RLMSState,<{m}_MOVE\n'
        t = t[:i] + t[i:].replace(old, f"""	dc.w	<_RLMSBossHurt,<mod{name}Hard
	dc.w	<_RLMSWait
{m}_DECIDE
	dc.w	<_RLMSQEnemyTarget
	dc.w	<_RLMSBossNext,<{m}_SOFT,<{m}_DASH
	dc.w	<_RLMSEnemyAnimState,<moa{n}_ATTACK,<{m}_BACK
{m}_DASH
	dc.w	<_RLMSBossDash
	dc.w	<_RLMSBossRun
	dc.w	<_RLMSState,<{m}_DECIDE
{m}_BACK
	dc.w	<_RLMSWait
	dc.w	<_RLMSQEnemyTarget
{m}_SOFT
	dc.w	<_RLMSBossSoft,<mod{name},<mod{name}Hard
{after}""", 1)
    # Dr. Schabbs stays away, and the engine's enemies attack less the farther away they are: he gets better odds
    for n in map(str.upper, SHY):
        t = once(t, f'<_RLMSEnemyMove,<moa{n}_ATTACK,', f'<_RLMSFarMove,<moa{n}_ATTACK,')
    save('objdata3.a', t)

    t = now('rlmobjects.a')
    i = t.index('\n_RLMSPatrol\n')
    t = t[:i] + once(t[i:], '\tmove\tr0,#<(_RLEnemyMovesE-2)\t\t; Move List Full?\n', '_RLMSBossRun\n\tmove\tr0,#<(_RLEnemyMovesE-2)\t\t; Move List Full?\n')
    save('rlmobjects.a', t.rstrip('\n') + f"""
;
;	* * * * * * *       BOSSES UNDER FIRE (Wolfenstein)       * * * * * * *
;
;	Attack or move? Attack more than half the time, however far away
;
_RLMSFarMove
	move	r2,#110
	move	r3,r2
	iwt	r15,#<_RLMSEnemyMove2
	nop
;
;	He has flinched (a shorter Time than others), unless he is dying. On the easiest Skill he stays easy to stop
;
_RLMSBossHurt
	from	r14
	to	r2
	add	#2
	move	r0,(<SkillLevel)
	moves	r0,r0
	beq	_RLMSBossData4
	nop
	move	r0,#100
	from	rStateCount
	sub	r0
	bpl	_RLMSBossData
	nop
	with	rStateCount
	sub	#{40 - FLINCH}
	bra	_RLMSBossData
	nop
;
;	He can flinch again, but never on the hardest Skill: 2nd Data
;
_RLMSBossSoft
	from	r14
	to	r2
	add	#4
	move	r0,(<SkillLevel)
	sub	#3
	bmi	_RLMSBossData
	nop
	inc	r14
	inc	r14
_RLMSBossData
	getb					; Other Data for him
	inc	r14
	move	r1,#rloMData
	with	r1
	add	rObj
	getbh
	stw	(r1)
_RLMSBossData4
	move	r14,r2
	jmp	r11
	sub	r0				; GO STATE
;
;	No Player in Sight: 1st State. Now and then: 2nd State. Else: go on
;
_RLMSBossNext
	move	r0,#rloTObj
	add	rObj
	ldw	(r0)
	dec	r0
	bmi	_RLMSBossNext4
	nop
	move	r0,#{DASHES}
	sub	rRandomNum
	bmi	_RLMSBossNext2
	inc	r14
	inc	r14
_RLMSBossNext4
	iwt	r15,#<_RLMSState
	nop
_RLMSBossNext2
	inc	r14
	inc	r14
	inc	r14
	jmp	r11
	sub	r0				; GO STATE
;
;	Off to the left or right
;
_RLMSBossDash
	move	r1,#$4000
	from	rRandomNum
	lsr
	bcc	_RLMSBossDash2
	nop
	move	r1,#$c000
_RLMSBossDash2
	lsr					; 35-66 Frames
	lsr
	add	#15
	add	#15
	to	rStateCount
	add	#5
	move	r2,#rloAngle
	with	r2
	add	rObj
	ldw	(r2)
	add	r1
	stw	(r2)
	jmp	r11
	sub	r0				; GO STATE
""")
    t = now('rlenemies4.a')
    i = t.index('\n_RLPatrol\n')
    t = t[:i] + once(t[i:], '\tfrom\trObj\t\t\t\t; R1, R2 = X, Y\n', """	from	rObj				; A Boss?
	add	#rloType
	ldb	(r0)
	sub	#otCacoDemon
	bmi	_RLPatrol1
	nop
	sub	#(otChainGunner-otCacoDemon)
	beq	_RLPatrol1
	nop
	iwt	r15,#<_RLBossRun
	nop
_RLPatrol1
	from	rObj				; R1, R2 = X, Y
""")
    save('rlenemies4.a', t.rstrip('\n') + """
;
;	* * * * * * *       A BOSS RUNS OFF (Wolfenstein)       * * * * * * *
;
_RLBossRun
	move	r0,#rloAngle
	to	r7
	add	rObj
	to	r3
	ldw	(r7)
	from	rObj				; A Wall? The other Way
	add	#rloFlags
	ldw	(r0)
	and	#rlpfEnemyBlocked
	beq	_RLBossRun2
	nop
	move	r0,#$8000
	with	r3
	add	r0
	from	r3
	stw	(r7)
_RLBossRun2
	iwt	r2,#<_RLMV17
	move	r4,r3
	iwt	r15,#<_RLEM4800
	nop
""")


def start():
    """The level data has no direction for enemies: wolf_wad.py puts it into the last two bits of X (tile centres are
    even), and into the last one of Y whether he is on patrol"""
    t = now('rlobjects.a')
    t = once(t, '\tldy\t#rlpAngle\t\t\t\t; Angle\n\tlda\t[Temp4],y\n', '''	ldy	#rlpAngle				; Angle
	lda	1,s					; Flags/Type
	cmp	#(otSoldier<<8)
	lda	[Temp4],y
	bcc	_RILO5500
	lda	2,s					; Enemies: bosses always see him
	and	#$00ff
	cmp	#(otDemon+1)
	bcc	_RILO5450
	cmp	#otChainGunner
	beq	_RILO5450
	lda	#0
	bra	_RILO5500
_RILO5450
	lda	sfxR7					; X Coordinate, Bits 0-1
	and	#3
	xba
	asl	a
	asl	a
	asl	a
	asl	a
	asl	a
	asl	a
	inc	a					; Bit 0: he has not noticed him yet
_RILO5500
''')
    t = once(t, '\tlda\t>(^_MObjData<<16)+rlmodSleepA,x\t\t; Animation\n\tsta\t!RAM7AStart+rloAnim,y\n', '''	lda	>(^_MObjData<<16)+rlmodSleepA,x		; Animation
	sta	!RAM7AStart+rloAnim,y
	lda	sfxR8					; On Patrol: Y Coordinate, Bit 0
	lsr	a
	bcc	_RILO7600
	lda	!RAM7AStart+rloState,y
	clc
	adc	#14
	sta	!RAM7AStart+rloState,y
	lda	!RAM7AStart+rloAnim,y
	clc
	adc	#7
	sta	!RAM7AStart+rloAnim,y
_RILO7600
''')
    save('rlobjects.a', t)
    t = now('rlram7.a')
    save('rlram7.a', once(t, '\nDeathCam\t', '\nNoise\t\t\tds.w\t1\t\t; Wolfenstein: a Shot was heard (Frames)\nDeathCam\t').replace(
        '\n\n\nRAM7BEnd\n', '\nWakeWait\t\tds.w\t1\t\t; Wolfenstein: Time to react\nPatrolLevel\t\tds.w\t1\t\t; whose Arrows\n\n\nRAM7BEnd\n'))
    t = now('rlplayer.a')
    save('rlplayer.a', once(t, '\tsta\tDeathCam\n', '\tsta\tDeathCam\n\tsta\tNoise\n\tlda\t>Level\n\tsta\tPatrolLevel\n\tlda\t#0\n'))


if __name__ == '__main__':
    n = pictures()
    states()
    a = patrols()
    views()
    notice()
    moves()
    bosses()
    start()
    print(f'enemies from four sides, {a} arrows for the patrols: {n} of 256 pictures')
