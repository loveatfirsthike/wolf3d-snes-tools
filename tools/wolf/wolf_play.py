"""The original's status bar, score, lives and weapons in the engine (run after wolf_engine.py; the pictures come from
wolf_hud.py). Files wolf_engine.py also changes are taken as it left them, all others from their '.doom2' copy."""
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
import wolf_data as W  # noqa: E402
import wolf_hud as U  # noqa: E402
import wolf_spear  # noqa: E402
from wolf_engine import FX, SOURCE, once, save, src  # noqa: E402

CUT = os.path.join(FX, 'HD3', 'REALITY', 'CUT')
FACE = 8                                # number of BJ's first face picture (see wolf_hud.py)
POINTS = {'Soldier': 1, 'ChainGunner': 4, 'Sergeant': 5, 'Demon': 2, 'Trooper': 7, 'LostSoul': 2, 'CacoDemon': 20,
          'HellKnight': 50, 'Revenant': 50, 'CyberDemon': 50}            # hundreds: guard, officer, SS, dog, mutant ...
if W.NOCTURNAL:
    POINTS['SpiderDemon'] = 50                                          # Gretel
if W.SPEAR:
    POINTS['SpiderDemon'] = POINTS['CacoDemon'] = 50                    # the Ubermutant, the Angel of Death
TREASURE = {'ArmorBonus': 1, 'ArmorGreen': 5, 'ArmorBlue': 10, 'BackPack': 50}      # cross, chalice, chest, crown
LIVES, MAX_LIVES, BULLETS, MAX_BULLETS, NEXT_LIFE = 3, 9, 8, 99, 400
TICS = 5                                # one DOS weapon step: 6 tics at 70 Hz = 5 frames at 60 Hz
SCORE_MAX = 9999


def now(name):
    src(name)
    return open(os.path.join(SOURCE, name), 'rb').read().decode('latin-1').replace('\r\n', '\n')


def between(t, start, end, new):
    """Replace everything from `start` up to (not including) `end`"""
    assert t.count(start) == 1, (t.count(start), start)
    i = t.index(start)
    j = t.index(end, i + len(start))
    return t[:i] + new + t[j:]


def variables():
    """Bullets, score and lives move into the block the SNES side gets a copy of every frame."""
    t = now('rlram7.a')
    t = once(t, 'WeaponBullets\t\tds.w\t1\t\t; #Bullets (Pistol/ChainGun)\nWeaponShells\t\tds.w\t1\t\t; #Shells (ShotGun)\n'
                'WeaponRockets\t\tds.w\t1\t\t; #Rockets (Rocket)\n', '')
    t = once(t, "PlayerArms\t\tds.b\t1\t\t; Player's Weapons\n",
             "PlayerArms\t\tds.b\t1\t\t; Player's Weapons\nWeaponBullets\t\tds.w\t1\t\t; #Bullets\n"
             "WeaponShells\t\tds.w\t1\t\t; Wolfenstein: Score/100\nWeaponRockets\t\tds.w\t1\t\t; Wolfenstein: Lives\n")
    save('rlram7.a', t)


def status_bar():
    x = {k: v[0] for k, v in U.BOXES.items()}
    t = src('rlstatus.i')
    for name, value in (('StatFacePosX', x['face'] + 1), ('StatArmsPosX', x['weapon'] + 1), ('StatArmsPosY', 8)):
        t, n = re.subn(rf'^({name}\s+equ\s+RLStatStartPix[XY]\+)\d+', rf'\g<1>{value}', t, flags=re.M)
        assert n == 1, name
    save('rlstatus.i', t)

    digits = [x['floor'] + 5, x['floor'] + 13] + [U.SCORE_X + U.PITCH * k for k in range(4)] + [x['lives'] + 8] + \
             [x['health'] + 3 + 8 * k for k in range(3)] + [x['ammo'] + 4 + 8 * k for k in range(2)]
    t = src('rlstatus.a')
    t = once(t, '\tlda\t#%1000000000000000\t\t; 2x2, HMsb=0\n', '\tlda\t#%1010101000000000\t\t; 2x2, HMsb=0\n')
    keys = re.search(r'(?:\tdc\.w\t\(\(StatKey[^\n]*\n)+;\n', t)
    t = t[:keys.start()] + t[keys.end():]
    t = between(t, '\tdc.w\t((StatAmmoPosY+00)<<8)+(StatAmmoPosX+00)', '\n\n;\n;\t* * * * * * *       TRANSFER LISTS',
                ''.join(f'\tdc.w\t((RLStatStartPixY+{U.DIGIT_Y})<<8)+(RLStatStartPixX+{d}),(%00111100<<8)\n' for d in digits))
    nums = ''
    for name, var, last, count in (('SCORE', 'WeaponShells', 25, 4), ('LIVES', 'WeaponRockets', 26, 1),
                                   ('HEALTH', 'PlayerHealth', 29, 3), ('AMMO', 'WeaponBullets', 31, 2)):
        nums += f'''	ldx	({var}+RLSNESGSUXVarsO)	; {name}
''' + (f'''	beq	_RLUSB200			; The two painted zeros are enough
	cpx	#{SCORE_MAX}
	bcc	_RLUSB100
	ldx	#{SCORE_MAX}
_RLUSB100
	ldy	#({last}*4)
	lda	#{count}
	jsr	_RLStatNum
	bra	_RLUSB300
_RLUSB200
	ldy	#({last}*4)
	lda	#{count}
	jsr	_RLStatBlank
_RLUSB300
''' if name == 'SCORE' else f'''	ldy	#({last}*4)
	lda	#{count}
	jsr	_RLStatNum
''')
    t = between(t, '_RLUpdateStatusBar\n', ';\n;\t* * * * * * *       TABLE OF SPRITE NUMBERS FOR STATUS DIGITS', f'''_RLUpdateStatusBar
	mode	'AX!'
	ldx	Level				; FLOOR
	lda	>_RLFloorNums,x
	and	#$00ff
	tax
	mode	'a!'
	ldy	#(21*4)
	lda	#2
	jsr	_RLStatNum
{nums};
	lda	#(rlfStatus)				; Status Built
	trb	RLFlags
	rts
;
;	>>>   ONE NUMBER   <<<
;
;	.X = Number, .Y = OAM Offset of its LAST Digit, .A = #Digits
;
	mode	'aX'
_RLStatNum
	xba					; #Digits stays in B
_RLSN200
	stx	WRDIVL
	lda	#10
	sta	WRDIVB
	lda	#(RLStatStartPixY+{U.DIGIT_Y})
	sta	OAMA+oamsY,y
	nop
	nop
	nop
	nop
	nop
	nop
	nop
	ldx	_RDMPYL				; Remainder = Digit
	lda	>_RLStatNumOAMs,x
	sta	OAMA+oamsChr,y
	dey
	dey
	dey
	dey
	xba
	dec	a
	beq	_RLSN900
	xba
	ldx	_RDDIVL				; More Digits?
	bne	_RLSN200
_RLSN400
	lda	#MaxViewScanLines		; No, hide Leading Zeros
	sta	OAMA+oamsY,y
	dey
	dey
	dey
	dey
	xba
	dec	a
	beq	_RLSN900
_RLStatBlank
	xba
	bra	_RLSN400
_RLSN900
	rts
;
;	>>>   FLOOR NUMBER OF EACH LEVEL SLOT   <<<
;
_RLFloorNums
''' + ''.join(f'\tdc.b\t{({21: 18}.get(W.MAPS[k], W.MAPS[k]) if W.SPEAR else (W.MAPS[k] - 1) % 10 + 1) if k < len(W.MAPS) else 1}\n' for k in range(31)))

    # the face: 7 looks by health, as in the original, 3 pictures each
    t = between(t, ';	with	r0				; >>16\n', '\n_RCFA200\n', '''	move	r1,#100				; Look = (100-Health)/16
	from	r1
;	to	r0
	sub	r0
	bpl	_RCFA100
	nop
;	with	r0
	sub	r0
_RCFA100
;	with	r0
	lsr
;	with	r0
	lsr
;	with	r0
	lsr
;	with	r0
	lsr
	move	r4,#<_FacesNormalList		; Base of FacesNormalList
	move	r1,#(_FacesNormalList0-_FacesNormalList)
;	with	r0
	umult	r1
	with	r4
	add	r0''')
    # looks: left, straight, right in the original's restless order
    steps = [(1, 15), (0, 20), (1, 20), (2, 20), (1, 20), (0, 25), (1, 9), (0, 20),
             (1, 20), (2, 15), (1, 20), (0, 15), (1, 25), (2, 20), (1, 9), (2, 25)]
    lists = '_FacesNormalList\n'
    for level in range(7):
        pairs = [f'({FACE + 3 * level + k}*2),{n}' for k, n in steps]
        lists += f'\tdc.b\t{",".join(pairs[:8])}\n\tdc.b\t{",".join(pairs[8:])},-1\n' + ('_FacesNormalList0\n' if not level else '')
    none = '\tdc.b\t-1,-1,-1\n' * 5
    t = between(t, '_FacesInvulnerableList\n', '_FacesDeadList\n',
                f'_FacesInvulnerableList\n\tdc.b\t(1*2),10,-1\n_FacesGatling\t\t\t\t\t; the grin for the gatling gun\n\tdc.b\t(2*2),120,-1\n'
                f'_FacesGetItemList\n_FacesGetItem2List\n_FacesHitList\n{none}{lists}')
    save('rlstatus.a', t)

    t = src('rlirq.a')
    t = once(t, '\tlda\t#(23*2)\t\t\t\t; Transfer OAM structure\n', '\tlda\t#(20*2)\t\t\t\t; Transfer OAM structure\n')
    t = once(t, '\tlda\t#<(OAMA+(23*4))\n', '\tlda\t#<(OAMA+(20*4))\n')
    t = once(t, '\tlda\t#(9*4)\t\t\t\t; #Bytes to transfer\n', '\tlda\t#(12*4)\t\t\t\t; #Bytes to transfer\n')

    def key(tile, top):
        return ''.join(f'''	lda	#<(RLStatKeysDefRAM+({tile + k}*32))
	sta	DMA7A1L
	lda	#(1*32)
	sta	DMA7NUML
	lda	#(vmSTATDEF+(({top + k}*27+{U.KEY_COL})*16))
	sta	VMADDL
	lda	#(1<<7)				; MDMAEN / HDMAEN
	sta	MDMAEN
''' for k in (0, 1))
    t = between(t, '\ttxa\t\t\t\t\t; BLUE KEY?\n', ';\n;\t>>>   TRANSFER STATUS BAR PLAYER WEAPON   <<<',
                f'\ttxa\t\t\t\t\t; SILVER KEY? (drawn into the bar itself)\n\tand\t#%00000001\n\tbeq\t_RIBDrawA240\n{key(0, 2)}'
                f'_RIBDrawA240\n\ttxa\t\t\t\t\t; GOLD KEY?\n\tand\t#%00000100\n\tbeq\t_RIBDrawA400\n{key(2, 0)}')
    save('rlirq.a', t)
    t = src('rlinit.a')
    save('rlinit.a', once(t, '\tlda\t#((vmSTATDEF-vmCHR2)/(32/2))+$2000\t', '\tlda\t#((vmSTATDEF-vmCHR2)/(32/2))+$3c00\t'))
    t = src('rlplayer.a')
    save('rlplayer.a', once(t, '\tlda\t#(18*2)\t\t\t\t; NORMAL Face\n', f'\tlda\t#({FACE + 1}*2)\t\t\t\t; NORMAL Face\n'))


def game():
    """Score, lives and what a new life starts with"""
    t = now('rage.a')
    t = once(t, "\tlda\t#50\t\t\t\t; Player's Bullets\n", f"\tlda\t#{BULLETS}\t\t\t\t; Player's Bullets\n")
    t = once(t, "\tstz\t_PlayerRockets\t\t\t; Player's Rockets\n\tstz\t_PlayerCells\t\t\t; Player's Cells\n",
             f'\tlda\t#{LIVES}\t\t\t\t; Lives\n\tsta\t_PlayerRockets\n\tlda\t#{NEXT_LIFE}\t\t\t\t; Points/100 to the next Life\n\tsta\t_PlayerCells\n')
    t = between(t, "\tmode\t'A!'\n\tlda\t#100\t\t\t\t; DIED -- RESTART WITH 100% HEALTH\n", ';\n;\t>>>   NEW GAME   <<<',
                f'''	inc	a				; -1 = RESTART, -2 = DIED
	mode	'A!'
	beq	RAGE7100
	lda	WeaponRockets			; DIED: any Life left?
	beq	RAGE7150			; No, GAME OVER!
	dec	a
	sta	_PlayerRockets
	lda	WeaponShells			; The Score goes back to the Floor's Start
	sec
	sbc	_PlayerShells
	clc
	adc	WeaponCells
	sta	_PlayerCells
	lda	#{BULLETS}
	sta	_PlayerBullets
	lda	#((wtbFist|wtbPistol)<<8)
	sta	_PlayerKeys
	lda	#wtPistol
	sta	_PlayerWeapon
RAGE7100
	lda	#100
	sta	_PlayerHealth
	jmp	RAGE5000			; RESTART LEVEL
RAGE7150
	jsl	CheckSumVars			; GAME OVER: back to the Title
	jmp	RAGE2000
''')
    t = once(t, '\tand\t#$00ff\n\tbra\tRAGE4000\n', '\tand\t#$00ff\n\tjmp\tRAGE4000\n')
    save('rage.a', t)

    t = src('objdata2.a')
    names = re.findall(r'^\totMAC\tot(\w+)', now('rlobjects.i'), re.M)
    last = max(names.index(n) for n in POINTS)
    save('objdata2.a', t.rstrip('\n') + '\n\n;\n;\t>>>   POINTS/100 FOR EACH KILL, BY OBJECT TYPE   <<<\n;\n\tpublic\t_KillPoints\n_KillPoints\n' +
         ''.join(f'\tdc.b\t{POINTS.get(n, 0)}\t\t\t\t; {n}\n' for n in names[:last + 1]) + ('\tdc.b\t0\n' if last % 2 == 0 else ''))
    t = src('rlmobjects3.a')
    t = once(t, '\tinc\tr2\n\tfrom\tr2\n\tsbk\n;\n;\t>>>   UPDATE OBJECT\'S REMAINING HEALTH   <<<\n',
             '\tinc\tr2\n\tfrom\tr2\n\tsbk\n\tmove\tr2,r11\t\t\t\t; Points for it\n\tlink\t#4\n\tiwt\tr15,#<_RLKillScore\n\tnop\n'
             '\tmove\tr11,r2\n\tsub\tr0\n;\n;\t>>>   UPDATE OBJECT\'S REMAINING HEALTH   <<<\n')
    save('rlmobjects3.a', t)

    t = src('rlmenus.a')                 # the cheat: four guns and all the bullets, score and lives stay
    t = once(t, '\tora\t#(wtbFist|wtbPistol|wtbShotGun|wtbChainSaw|wtbChainGun|wtbRocket|wtbPlasma|wtbBFG)\n',
             '\tora\t#(wtbFist|wtbPistol|wtbShotGun|wtbChainGun)\n')
    t = between(t, '\tlda\t>BackPack\t\t\t; Bag of Holding doubles the maximum\n', ';\n;\t>>>   ALL KEYS   <<<',
                f'\tlda\t#{MAX_BULLETS}\n\tsta\t>WeaponBullets\n\tsec\t\t\t\t\t; EXIT MENUS\n\trts\n')
    save('rlmenus.a', t)


def items():
    t = now('rlmove7.a')
    from wolf_engine import row
    for name, code in [('RocketLauncher', '_IShotGun'), ('Sergeant', '_IShotGun'), ('Soldier', '_IClipDrop'),
                       ('ChainGunner (Doom II)', '_IClipDrop')] + [(n, f'_ITreasure{p}') for n, p in TREASURE.items()]:
        t = row(t, '_RLItemCode', name, f'<({code})')
    save('rlmove7.a', t)

    t = now('rlmove8.a')
    i = t.index('_IBackPack\n')          # no backpacks here
    t = t[:i] + t[t.index(';\n;\t* * * * * * *       CLIP       *'):]
    t = once(t, '_IClip\n\tmove\tr4,#8\n', '_IClipDrop\n\tmove\tr4,#4\t\t\t\t; a dead guard\'s clip\n\tbra\t_IClip2\n\tnop\n_IClip\n\tmove\tr4,#8\n')
    t = once(t, '_IClip2\n\tmove\tr12,#<_RM7XY1000\n', '''_IClip2
	move	r12,#<_RM7XY1000
	move	r0,(<WeaponBullets)		; Out of Bullets until now?
	moves	r0,r0
	bne	_IClip3
	nop
	move	r6,#<(PlayerArms)		; Yes, take the best Gun again
	to	r6
	ldb	(r6)
	move	r2,#wtChainGun
	move	r0,#wtbChainGun
;	with	r0
	and	r6
	bne	_IClip2A
	nop
	move	r2,#wtShotGun
	move	r0,#wtbShotGun
;	with	r0
	and	r6
	bne	_IClip2A
	nop
	move	r2,#wtPistol
_IClip2A
	move	(<WeaponNext),r2
''')
    t = once(t, '\tmove\tr1,#200\t\t\t\t; 200 Max. Bullets\n', f'\tmove\tr1,#{MAX_BULLETS}\t\t\t\t; Max. Bullets\n')
    t = between(t, '_ISoulSphere\n', ';\n;\t* * * * * * *       HEALTH BONUS', f'''_ISoulSphere
	move	r0,(<WeaponRockets)		; ONE-UP: one more Life
	move	r1,#{MAX_LIVES}
	cmp	r1
	bge	_ISS200
	nop
	inc	r0
	sbk
_ISS200
	move	r4,#25				; 25 Bullets
	move	r12,#<_ISS300
	link	#4
	iwt	r15,#<_IClip3
	nop
_ISS300
	move	r4,#-100			; and full Health
	move	r11,#<_RM7XY8000
	with	r11
	bra	_IHealth
	to	r12
''')
    t = between(t, '_IArmorBonus\n', ';\n;\t* * * * * * *       ARMOR GREEN', ''.join(
        f'_ITreasure{p}\n\tmove\tr4,#{p}\t\t\t\t; {100 * p} Points\n' + ('\tbra\t_RLAddScore\n\tnop\n' if p != 50 else '')
        for p in TREASURE.values()) + f''';
;	* * * * * * *       ADD TO SCORE       * * * * * * *
;
;	R4  = Points/100 (R0 and R4 are lost)
;	R11 = Return Address
;
_RLAddScore
	move	r0,(<WeaponShells)
;	with	r0
	add	r4
	sbk
	move	r0,(<WeaponCells)		; Every {100 * NEXT_LIFE} Points: another Life
;	with	r0
	sub	r4
	beq	_RLAS200
	nop
	bpl	_RLAS400
	nop
_RLAS200
	move	r4,#{NEXT_LIFE}
;	with	r0
	add	r4
	sbk
	move	r0,(<WeaponRockets)
	move	r4,#{MAX_LIVES}
	cmp	r4
	bge	_RLAS500
	nop
	inc	r0
_RLAS400
	sbk
_RLAS500
	jmp	r11
	nop
;
;	* * * * * * *       POINTS FOR A KILL       * * * * * * *
;
;	R13 = RLObject, ROM Bank = _MObjData's (R0, R4 and R14 are lost)
;
_RLKillScore
	move	r0,#rloType
;	with	r0
	add	r13
;	to	r0
	ldb	(r0)
	move	r4,#<_KillPoints
;	from	r0
	to	r14
	add	r4
	to	r4
	getb
	bra	_RLAddScore
	nop
''')
    # the machine gun lives in the shotgun's place, both guns come with 6 bullets
    t = between(t, '\n_IShotGun\n', '\n_IWeapon\n', '''
_IShotGun
	move	r4,#6				; MACHINE GUN
	move	r3,#wtbShotGun
	move	r2,#wtShotGun
	move	r11,#<_IWeapon
	move	r12,r11
	iwt	r15,#<_IClip3
	nop''')
    t = once(t, '_IChainGun\n\tmove\tr4,#20\t\t\t\t; CHAINGUN\n', '''_IChainGun
	move	r0,#<_FacesGatling		; BJ likes this one
	move	(<PlayerFaceAnim),r0
	move	r0,#1
	move	(<PlayerFaceCount),r0
	move	r4,#6				; GATLING GUN
''')
    save('rlmove8.a', t)


def weapons():
    """Four guns with the original's pictures and timing: one step of a shot takes 6 tics. The guns fire on the
    first step, not the second: the engine already needs a moment from the button to the picture."""
    def states(name, tag, first, steps):
        s = f';\n;\t* * * * * * *       {name} STATE TABLE       * * * * * * *\n;\n'
        for part, code in (('UP', '_RLRaiseWeapon'), ('DOWN', '_RLLowerWeapon'), ('', '_RLReadyWeapon')):
            s += f'ws{tag}{part}\n\tdc.w\t<{code}\n\tdc.b\t1\n\tdc.b\t0\n\tdc.w\t<ws{tag}{part}\n'
        for k, (code, frame) in enumerate(steps, 1):
            nxt = f'ws{tag}{k + 1 if k < len(steps) else ""}'
            s += f'ws{tag}{k}\n\tdc.w\t<{code}\n\tdc.b\t{TICS}\n\tdc.b\t{4 * frame}\n\tdc.w\t<{nxt}\n'
        return s + first + '\n'
    t = src('rlweapons2.a')
    t = between(t, ';\n;\t* * * * * * *       FIST STATE TABLE', ';\n;\t* * * * * * *       CHAINSAW STATE TABLE',
                states('KNIFE', 'FIST', '', [('_RLWeaponNull', 1), ('_RLFireFist', 2), ('_RLWeaponNull', 3), ('_RLWeaponNull', 4)]) +
                states('PISTOL', 'PISTOL', '', [('_RLFirePistol', 2), ('_RLWeaponLight0', 3), ('_RLWeaponNull', 1), ('_RLWeaponNull', 4)]) +
                states('MACHINE GUN', 'SHOTGUN', 'wLoopMachineGun\n\tdc.w\t<wsSHOTGUN1\n',
                       [('_RLFireShotGun', 2), ('_RLWeaponLight0', 3), ('_RLHoldMachineGun', 4)]))
    t = between(t, ';\n;\t* * * * * * *       CHAINGUN STATE TABLE', ';\n;\t* * * * * * *       ROCKET STATE TABLE',
                states('GATLING GUN', 'CHAINGUN', 'wLoopGatling\n\tdc.w\t<wsCHAINGUN1\n',
                       [('_RLFireChainGun', 2), ('_RLGatlingShot2', 3), ('_RLHoldGatling', 4)]))
    t = once(t, '\tdc.w\t<WeaponShells\nwChainSawData\n', '\tdc.w\t<WeaponBullets\t\t\t; the Machine Gun\nwChainSawData\n')
    t = once(t, ';\n;\t* * * * * * *       WEAPON LIGHT 0       * * * * * * *\n', ''';
;	* * * * * * *       AUTOMATIC FIRE       * * * * * * *
;
;	Keep firing while the button is held and there are bullets
;
_RLHoldGatling
	move	r1,#<wLoopGatling
	bra	_RLHoldFire
	nop
_RLHoldMachineGun
	move	r1,#<wLoopMachineGun
_RLHoldFire
	move	r0,(<WeaponBullets)
	moves	r0,r0
	beq	_RLWeaponLight0
	nop
	move	r0,(<(PlayerJoy+RLGSUSNESXVarsO))
	move	r2,#pjFIRE
;	with	r0
	and	r2
	beq	_RLWeaponLight0
	nop
	move	r14,r1
	iwt	r15,#<_RLDWS2200		; straight to the next Shot
	nop
;
;	The Gatling Gun's second Shot
;
_RLGatlingShot2
	move	r0,(<WeaponBullets)
	moves	r0,r0
	beq	_RLWeaponLight0
	nop
	iwt	r15,#<_RLFireChainGun
	nop

;
;	* * * * * * *       WEAPON LIGHT 0       * * * * * * *
;
''')
    save('rlweapons2.a', t)

    t = src('rlweapons3.a')
    t = once(t, '\tmove\trDamage,#((3<<8)|7)\t', '\tmove\trDamage,#((4<<8)|7)\t')          # pistol = the other guns
    t = once(t, '\tmove\trDamage,#((32<<8)|3)\t\t; Damage Multiplier / Points\n\tmove\trSoundEffect,#shotgn_eff\t; Sound Effect\n'
                '\tmove\trAmmoCount,#1\t\t\t; #Ammo to subtract\n\tmove\tr0,#16\t\t\t\t; Light Level\n',
             '\tmove\trDamage,#((4<<8)|7)\t\t; Damage Multiplier / Points\n\tmove\trSoundEffect,#pistol_eff\t; Sound Effect\n'
             '\tmove\trAmmoCount,#1\t\t\t; #Ammo to subtract\n\tmove\tr0,#8\t\t\t\t; Light Level\n')
    # a bullet does 3-48, about the DOS game's 0-42 from afar and 0-63 up close; the knife 2-16 (there 0-15)
    t, k = re.subn(r'\tmove\trDamage,#\(\(4<<8\)\|7\)', '\tmove\trDamage,#((3<<8)|15)', t)
    assert k >= 3, k
    save('rlweapons3.a', t)

    t = src('rlweapons.a')
    for name, n in (('Fist', 4), ('Pistol', 3), ('ShotGun', 6), ('ChainGun', 3)):
        t = once(t, f'\tdc.w\t{n}\t\t\t\t; {name}\n', f'\tdc.w\t5\t\t\t\t; {name}\n')
        t = re.sub(rf'^WeaponFrameList{name}\n(?:\tdc\.w[^\n]*\n)+', f'WeaponFrameList{name}\n' +
                   ''.join(f'\tdc.w\t{4 * k},-1\n' for k in range(5)), t, flags=re.M)
    save('rlweapons.a', t)

    rows = json.load(open(U.OUT))['rows']
    for name, (_, _, file) in U.WEAPONS.items():
        p = os.path.join(CUT, 'CutList' + name)
        if not os.path.exists(p + '.doom2'):
            shutil.copyfile(p, p + '.doom2')
        t = open(p + '.doom2', 'rb').read().decode('latin-1').replace('\r\n', '\n')
        i = t.index('# inputDirectory')
        head = re.sub(r'^# palette .*$', f'# palette                   {rows[name] - 8}    1:7   (for output only)', t[:i], flags=re.M)
        open(p, 'w', encoding='latin-1', newline='\n').write(
            head + f'# inputDirectory    RLART:CUT/{name}/\n    {{\n\t{{\n\t    {{\n\t    # palette {rows[name] - 8}\n' +
            ''.join(f'\t    {file}{c}0\n' for c in 'ABCDE') + '\t    }\n\t}\n    # outputName1Time   *\n    }\n')
        for c in 'ABCDE':
            shutil.copyfile(os.path.join(U.GUNS_OUT, name, f'{file}{c}0.LBM'),
                            os.path.join(U.ART, 'CUT', name, f'{file}{c}0.LBM'))


# health on the four skills, as in the DOS game (the Demon is the dog, and so on)
HEALTH = {'Demon': 1, 'Soldier': 25, 'ChainGunner': 50, 'Sergeant': 100, 'Trooper': (45, 55, 55, 65),    # dog, guard, officer, SS, mutant
          'CacoDemon': (200, 300, 400, 500), 'CyberDemon': (850, 950, 1050, 1200),                       # false Hitler, Hitler in armour
          'HellKnight': (1700, 1900, 2100, 2400), 'Revenant': (850, 950, 1550, 2400),                      # Hans (twice the DOS game's), Dr. Schabbs
          'SpiderDemon': (500, 700, 800, 900)}                                                           # Hitler without it
if W.NOCTURNAL:                                                                    # Gretel and General Fettgesicht: like Hans
    HEALTH['SpiderDemon'] = HEALTH['CyberDemon'] = HEALTH['HellKnight']
if W.SPEAR:                                                                        # like Hans, each a little stronger; the DOS game's
    HEALTH.update({'HellKnight': (1700, 1900, 2100, 2400), 'Revenant': (1800, 2000, 2200, 2500),    # have 850-1450 on the first skill
                   'SpiderDemon': (1900, 2100, 2300, 2600), 'CyberDemon': (2000, 2200, 2400, 2700),
                   'CacoDemon': (2200, 2400, 2600, 3000), 'LostSoul': (5, 10, 15, 25)})             # Spectres


def health():
    t, table = now('objdata2.a'), []
    for name, hp in HEALTH.items():
        many = hp if isinstance(hp, tuple) else None
        value = f'$8000+{8 * len(table)}' if many else str(hp)
        t, k = re.subn(rf'^(mod{name}\n\tdc\.w\t)[^\n]*', rf'\g<1>{value}\t\t\t; {name.upper()}', t, flags=re.M)
        assert k == 1, name
        if name == 'SpiderDemon':
            table[-1] += '_HitlerHealth\n'
        if name == 'LostSoul':
            table[-1] += '_SpectreHealth\n'
        table += [f'\tdc.w\t{",".join(map(str, many))}\t\t; {name}\n'] if many else []
    # far damage and pain: the mutant shoots like a guard, the bosses' guns; ghosts can't be hurt
    more = (('RevMissile', 7, '((10<<8)|7)'), ('SpiderDemon', 4, '163')) if W.NOCTURNAL else ()     # a rocket; Gretel flinches like Hans
    if W.SPEAR:
        more = ('RevMissile', 7, '((10<<8)|7)'), ('FireBall2', 7, '((10<<8)|7)'), ('SpiderDemon', 4, '163'), ('Revenant', 7, '((4<<8)|7)')
    for name, row, value in (('Trooper', 7, '((3<<8)|3)'), ('CyberDemon', 7, '((4<<8)|7)'), ('HellKnight', 7, '((4<<8)|7)'), ('RevMissile', 7, '((8<<8)|7)'), *(() if W.SPEAR else (('LostSoul', 0, '32000'),)), ('LostSoul', 4, '0'), *more):
        i = t.index(f'\nmod{name}\n') + len(name) + 5
        rows = t[i:].split('\n', 10)
        rows[row], k = re.subn(r'^(\tdc\.[bw]\t)\S+', rf'\g<1>{value}', rows[row])
        assert k == 1, (name, row)
        t = t[:i] + '\n'.join(rows)
    t = once(t, '\n_MObjData\n', '\n;\n;\tHEALTH ON EACH SKILL ($8000 + offset in rlmodHealth)\n;\n_SkillHealth\n' + ''.join(table) + '_MObjData\n')
    save('objdata2.a', once(t, '\tpublic\t_MObjData\n', '\tpublic\t_MObjData\n\tpublic\t_SkillHealth\n'))
    t = src('rlobjects.a')
    save('rlobjects.a', once(t, '\tlda\t>(^_MObjData<<16)+rlmodHealth,x\t\t; Health\n', """\tlda\t>(^_MObjData<<16)+rlmodHealth,x\t\t; Health
	bpl	_RILO7400
	phx						; It depends on the Skill
	and	#$7fff
	lsr	a
	clc
	adc	>_SkillLevel
	asl	a
	tax
	lda	>_SkillHealth,x
	plx
_RILO7400
"""))
    # the engine hands the skill to the Super FX only when the console starts, before anyone could choose one
    t = now('rlobjects.a')
    save('rlobjects.a', once(t, '\tldx\tSkillLevel\t', '\tlda\t>_SkillLevel\n\tsta\tSkillLevel\n\tldx\tSkillLevel\t'))


def automap():
    """Lines in colours the palette still has; only what the player has seen is on the map, so no secret shows."""
    t = src('rlautomap.a')
    for n, s in json.load(open(U.OUT))['automap'].items():
        t, k = re.subn(rf'^(amColour{n}\t+equ\t)\$[0-9a-f]+', rf'\g<1>${s:02x}', t, flags=re.M)
        assert k == 1, n
    # a closed door is solid too: ask for doors first
    t = once(t, '\tbcc\t_DAM3500-1\n\tibtx\tr0,#amColourRed\t\t\t; RED\n\tbra\t_DAM4000\n',
             '\tbcc\t_DAM3500\n\tnop\n\tibt\tr0,#rllfDoor\t\t\t; A closed Door?\n\tand\tr6\n\tbne\t_DAM3800\n\tnop\n'
             '\tibtx\tr0,#amColourRed\t\t\t; No, a Wall\n\tbra\t_DAM4000\n')
    save('rlautomap.a', t)
    t = now('rlplayer.a')
    save('rlplayer.a', once(t, '\tlda\t#1\t\t\t\t; Full map from the start (Doom II)\n', ''))


def alone():
    """Drawing the player's own body jumps through a pointer that only the XBAND modem's two-player code sets:
    if it ever happens in a one-player game, the Super FX runs into nowhere. Draw it like any other object."""
    t = src('rltraceo2.a')
    save('rltraceo2.a', once(t, '\tmove\tr15,(<PTTRO2SPlayer)\t\t; Yes, Determine FlipWidth\n', '\tnop\t\t\t\t\t; Yes (one player only): FlipWidth = 0\n\tnop\n\tnop\n'))


def bosses():
    """The big ones shout when they see BJ, and Hans leaves the gold key where he falls"""
    t = src('objdata3.a')
    for boss in ('HELLKNIGHT', 'CACODEMON', 'CYBERDEMON', 'SPIDERDEMON'):
        t = once(t, f'<_RLMSEnemySleep,<moa{boss}_MOVE,<mos{boss}_MOVE\n', f'<_RLMSEnemySleep,<moa{boss}_MOVE,<mos{boss}_AWAKE\n')
        t = once(t, f'\nmos{boss}_MOVE\n', f'\nmos{boss}_AWAKE\n\tdc.w\t<_RLMSEnemyAwake\n\tdc.w\t<_RLMSWait\nmos{boss}_MOVE\n')
    i, j = t.index('mosREVENANT_SLEEP\n'), t.index(';\n;\t* * * * * * *       MANCUBUS STATE TABLE')          # Dr. Schabbs: a plain boss
    a, b = t.index('mosCYBERDEMON_SLEEP\n'), t.index('mosSPIDERDEMON_SLEEP\n')
    plain = t[a:b].replace('CYBERDEMON', 'REVENANT').replace('CyberDemon', 'Revenant').replace('Walk+2', 'Walk+0').replace('Walk+3', 'Walk+1')
    plain = plain[:plain.rindex('(inRevenantDie+')]
    plain = plain[:plain.index('\nmoaREVENANT_DIE\n') + 1] + ''.join(f'\tdc.b\t8\n\tdc.b\t(inRevenantDie+{k})\n' for k in range(2)) .join(
        ('moaREVENANT_DIE\n', '\tdc.b\t$81\n\tdc.w\t<_RLMAEnemyDie\n\tdc.b\t1\n\tdc.b\t(inRevenantDie+2)\n\n'))
    t = t[:i] + plain + t[j:]

    # the ghosts keep coming and hurt whoever they touch
    t = once(t, '<_RLMSEnemyMove,<moaLOSTSOUL_ATTACK,', '<_RLMSD2Rev,<moaLOSTSOUL_ATTACK,')
    save('rlmobjects.a', once(now('rlmobjects.a'), '\tiwt\tr2,#196\n', '\tiwt\tr2,#32000\n'))

    def shots(name, picture, steps):
        nonlocal t
        i = t.index(f'\nmoa{name}_ATTACK\n') + len(name) + 12
        j = t.index(f'\tdc.b\t$80\n\tdc.w\t<moa{name}_MOVE\n', i)
        t = t[:i] + ''.join((f'\tdc.b\t$81\n\tdc.w\t<_RLMAQEnemyAttack,<{call}\n' if call else '') +
                            f'\tdc.b\t{n}\n\tdc.b\t(in{k if isinstance(k, str) else f"{picture}+{k}"})\n' for n, k, call in steps) + t[j:]
    shots('TROOPER', 'TrooperShoot', [(6, 0, None), (12, 1, '_RLEAShoot'), (6, 0, None), (12, 2, '_RLEAShoot')])
    shots('HELLKNIGHT', 'HellKnightShoot', [(16, 0, None)] + [(6, 1, '_RLEAShoot'), (5, 0, None)] * 4)
    shots('CYBERDEMON', 'CyberDemonShoot', [(16, 0, None)] + [(6, 1, '_RLEAShoot'), (5, 0, None)] * 3)
    shots('SPIDERDEMON', 'SpiderDemonShoot', [(16, 0, None)] + [(6, 1, '_RLEAShoot'), (5, 0, None)] * 3)
    shots('CACODEMON', 'CacoDemonBite', [(8, 0, None), (6, 1, None), (8, 2, '_RLEALaunchFireBall2'), (8, 1, None), (8, 2, '_RLEALaunchFireBall2')])
    shots('REVENANT', 'RevenantShoot', [(12, 0, None), (12, 1, '_RLEALaunchRevMissile')])
    rises, leaves = ('_RLMAHitlerRise', '_RLMASpiderDemonDie')                # out of the armour; the end
    if W.NOCTURNAL:
        rises, leaves = ('_RLMASpiderDemonDie', '_RLMAHansDie')               # Fettgesicht: the end; Gretel leaves the gold key
        # a rocket, then the gatling gun; Giftmacher's and Gretel's steps
        shots('CYBERDEMON', 'CyberDemonShoot', [(20, 0, None), (9, 1, '_RLEALaunchRevMissile')] + [(9, 'Extra+0', '_RLEAShoot'), (9, 'Extra+1', '_RLEAShoot')] * 2)
        for boss, old, new in (('REVENANT', ('Walk+0', 'Walk+1', 'Walk+0', 'Walk+1'), ('RevenantWalk+0', 'Extra+2', 'RevenantWalk+1', 'Extra+2')),
                               ('SPIDERDEMON', ('Walk+0', 'Walk+1', 'Walk+0', 'Walk+2'), [f'SpiderDemonWalk+{k}' for k in (0, 1, 2, 1)])):
            i = t.index(f'\nmoa{boss}_MOVE\n')
            j = t.index('\tdc.b\t$80', i)
            assert tuple(re.findall(r'(Walk\+\d)', t[i:j])) == old, boss
            steps = iter(new)
            t = t[:i] + re.sub(r'\(in\w+\+\d\)', lambda m: f'(in{next(steps)})', t[i:j]) + t[j:]
    for name, picture, old, new in (('CYBERDEMON', 'CyberDemonDie+4', '_RLMACyberDemonDie', rises),
                                    ('SPIDERDEMON', 'SpiderDemonDie+3', '_RLMACyberDemonDie', leaves),
                                    ('REVENANT', 'RevenantDie+2', '_RLMAEnemyDie', '_RLMASpiderDemonDie')):
        i = t.index(f'\nmoa{name}_DIE\n')
        j = t.index('\tdc.b\t$81', i)
        k = t.index(f'(in{picture})', j)
        assert k - j < 120 and old in t[j:k], name
        t = t[:j] + f'\tdc.b\t{120 if new == "_RLMASpiderDemonDie" else 8 if W.NOCTURNAL else 20}\n\tdc.b\t(in{picture})\n' + t[j:k].replace(old, new) + t[k:]
    save('objdata3.a', once(t, '\tdc.b\t(inHellKnightDie+1)\n\tdc.b\t$81\n\tdc.w\t<_RLMAEnemyDie\n',
                            '\tdc.b\t(inHellKnightDie+1)\n\tdc.b\t$81\n\tdc.w\t<_RLMAHansDie\n'))

    t = src('rlmobjects2.a')
    copies = ''.join("""	inc	r1
	inc	r1
	ldw	(r1)
	inc	r3
	inc	r3
	stw	(r3)
""" for _ in range(9))
    save('rlmobjects2.a', once(t, '\tCACHEE\t_RLMAObjects\n', f"""	CACHEE	_RLMAObjects
;
;	>>>   HITLER CLIMBS OUT OF HIS ARMOUR (Wolfenstein)   <<<
;
_RLMAHitlerRise
	move	r1,(<SkillLevel)
	with	r1
	add	r1
	move	r0,#<_HitlerHealth		; His new Health
	to	r14
	add	r1
	getb
	inc	r14
	getbh
	move	r1,#rloHealth
	with	r1
	add	rObj
	stw	(r1)
	move	r0,#otSpiderDemon
	from	rObj
	to	r1
	add	#rloType
	stb	(r1)
	move	r0,#<modSpiderDemon
	move	r1,#rloMData
	with	r1
	add	rObj
	stw	(r1)
	move	r0,#<mosSPIDERDEMON_AWAKE
	with	r1
	sub	#(rloMData-rloState)
	stw	(r1)
	sub	r0				; Go there at once
	with	r1
	sub	#(rloState-rloStateCount)
	stb	(r1)
	move	r14,#<moaSPIDERDEMON_MOVE
	jmp	r11
	nop
;
;	>>>   HANS HAS DIED: HE LEAVES THE GOLD KEY (Wolfenstein)   <<<
;
_RLMAHansDie
	move	(<ENBirthsPtr),rEnemyAttacks	; R8 is needed
	move	r0,(<RLNumMObjs)		; One more Object
	move	r1,#(MaxRLMObjects-1)
	cmp	r1
	blt	_RLMAHans0
	inc	r0
	iwt	r15,#<_RLMAHans9		; No Room
	nop
_RLMAHans0
	sbk
	move	r2,#<(_RLMObjects-rloSize)	; Find an empty one
	move	r1,#rloSize
_RLMAHans1
	with	r2
	add	r1
	ldw	(r2)
	inc	r0
	bne	_RLMAHans1
	nop
	from	r2				; Copy X, Y, Z, Velocity, Angle, Sector
	to	r3
	add	#(rloX-2)
	from	rObj
	to	r1
	add	#(rloX-2)
{copies}	move	r1,#<(rloX+2)			; Put it between Hans and the Player
	from	r2
	to	r3
	add	r1
	move	r4,(<MPPlayerObject)
	with	r4
	add	r1
	link	#4
	iwt	r15,#<_RLMAHansNear
	nop
	with	r3
	add	#4
	with	r4
	add	#4
	link	#4
	iwt	r15,#<_RLMAHansNear
	nop
	from	r2				; It is a gold Key to be picked up
	to	r3
	add	#rloFlags
	move	r0,#((otYellowKeyCard<<8)|rlpfActive|rlpfMovable|rlpfItem)
	stw	(r3)
	move	r0,#rloSector			; First Object of the Sector
	add	r2
	ldb	(r0)
	umult	#rlsdSize
	move	r1,#<(_RLSectorData+rlsdObjects)
	with	r1
	add	r0
	ldw	(r1)
	from	r2
	stw	(r1)
	move	r3,r2				; Key.Next
	stw	(r3)
	inc	r3
	inc	r3
	moves	r1,r0
	beq	_RLMAHans5
	inc	r1
	inc	r1
	from	r2				; Next.Previous = Key
	stw	(r1)
_RLMAHans5
	sub	r0				; Key.Previous = NULL
	stw	(r3)
_RLMAHans9
	move	r11,#<_RLMA3000
	move	rEnemyAttacks,(<ENBirthsPtr)
	iwt	r15,#<_RLMAEnemyDie
	nop
_RLMAHansNear					; (r3) += 15 towards (r4)
	to	r8
	ldw	(r3)
	ldw	(r4)
	sub	r8
	with	r8
	bpl	_RLMAHansNear2
	add	#15
	with	r8
	sub	#15
	with	r8
	sub	#15
_RLMAHansNear2
	from	r8
	stw	(r3)
	jmp	r11
	nop
"""))

    t = now('rlmove7.a')                  # that key is a movable object: picked up, it goes away for good
    i = t.index('\n_RM7XY8500\n')
    old = '\tstb\t(r2)\n\tmove\tr15,#<_RM7XY1000\t\t; Check Next Trigger Line/Item\n'
    assert old in t[i:i + 400]
    save('rlmove7.a', t[:i] + t[i:].replace(old, """	stb	(r2)
	move	r0,(<MVType)
	move	r1,#otYellowKeyCard
	sub	r1
	beq	_RM7XY8800
	nop
	move	r15,#<_RM7XY1000		; Check Next Trigger Line/Item
""", 1))
    if W.SPEAR:
        wolf_spear.bosses(now, once, save)


# The DOS game's chase speeds (Doom units a second), in steps of the engine's table (one step = 12 units a second)
SPEEDS = {'Soldier': 105, 'Sergeant': 140, 'ChainGunner': 175, 'Trooper': 105, 'Demon': 205, 'CacoDemon': 105, 'LostSoul': 205,
          'HellKnight': 105, 'Revenant': 105, 'CyberDemon': 105, 'SpiderDemon': 175}


if W.SPEAR:
    SPEEDS.update({'Revenant': 140, 'CyberDemon': 140, 'SpiderDemon': 205, 'LostSoul': 55})


def speeds():
    t, e = now('objdata2.a'), now('rlenemies7.a')
    for who, v in SPEEDS.items():
        i = t.index(f'\nmod{who}\n')
        j = t.index('\tdc.w\t<_RLMV', i)
        assert j - i < 80, who
        t = t[:j] + f'\tdc.w\t<_RLMV{round(v / 12)}\n' + t[t.index('\n', j) + 1:]
    e = e.rstrip('\n') + '\n;\n;\t>>>   DOS SPEEDS, THE SAME ON EACH DIFFICULTY (Wolfenstein)   <<<\n;\n'
    for n in sorted({round(v / 12) for v in SPEEDS.values()}):
        e += f'_RLMV{n}\n\tmvMAC\t{n}\n\tmvMAC\t{n}\n'
    save('objdata2.a', t)
    save('rlenemies7.a', e)


if __name__ == '__main__':
    variables()
    status_bar()
    game()
    items()
    weapons()
    health()
    automap()
    alone()
    bosses()
    speeds()
    print('status bar, score, lives and four weapons in')
