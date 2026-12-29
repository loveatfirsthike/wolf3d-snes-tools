#!/usr/bin/env python3
"""Spear of Destiny's own enemies and its Spear, for the engine (called by wolf_play.py and wolf_back.py).

Five bosses take the places of Doom II's big ones: Trans Grosse = Hell Knight, Barnacle Wilhelm = Revenant, the Ubermutant =
Spider Demon, the Death Knight = Cyber Demon, the Angel of Death = Caco Demon. The first four leave the gold key, the
Angel ends the game. The Spectres (Lost Souls) fade away when shot and rise again a few seconds later, but not while BJ
stands on them. The Spear on floor 18 takes BJ to floor 21, to the same spot, without a tally."""
import re
import textwrap

SPARK, ROCKET, SHOOT, TIRED = '_RLEALaunchFireBall2', '_RLEALaunchRevMissile', '_RLEAShoot', '_RLEATired'
GONE = 257                                              # frames a Spectre stays away (300 of the DOS game's)


def show(picture, *steps):
    """(frames, picture number) or a routine's name with its data"""
    out = ''
    for s in steps:
        if isinstance(s, str):
            out += '\tdc.b\t$81\n\tdc.w\t' + ','.join(f'<{x}' for x in s.split()) + '\n'
        else:
            out += f'\tdc.b\t{s[0]}\n\tdc.b\t(in{picture}+{s[1]})\n'
    return out


def go(name):
    return f'\tdc.b\t$80\n\tdc.w\t<{name}\n'


def fire(attack):
    return f'_RLMAQEnemyAttack {attack}'


def animations(t):
    """objdata3.a: all their pictures, in the DOS game's order"""
    def put(label, text):
        nonlocal t
        i = t.index(f'\n{label}\n') + len(label) + 2
        j = re.compile(r'^(?!\t).*$', re.M).search(t, i).start()           # up to the next label, comment or empty line
        t = t[:i] + text + t[j:]

    for slot, pic, walks, attack, dies, dead in (
            ('HELLKNIGHT', 'Trans', (0, 1, 2, 1), [(16, 3)] + [fire(SHOOT), (9, 4), fire(SHOOT), (9, 5)] * 2, (6, 7, 8), 9),
            ('REVENANT', 'Wilhelm', (0, 1, 2, 1), [(20, 3), fire(ROCKET), (9, 4)] + [fire(SHOOT), (9, 5), fire(SHOOT), (9, 6)] * 2, (7, 8, 9), 10),
            ('SPIDERDEMON', 'Uber', (0, 1, 2, 1), [(16, 3)] + [x for k in (4, 5, 6, 5) for x in (fire(SHOOT), (9, k))], (7, 8, 9, 10), 11),
            ('CYBERDEMON', 'Knight', (0, 1, 2, 1), [(20, 3), fire(ROCKET), (9, 4), fire(SHOOT), (9, 6), fire(ROCKET), (9, 5), fire(SHOOT), (9, 6)],
             (7, 8, 9, 10, 11), 12)):
        a = f'moa{slot}'
        put(a + '_SLEEP', show(pic, (8, 0)) + go(a + '_SLEEP'))
        put(a + '_MOVE', show(pic, *((8, k) for k in walks)) + go(a + '_MOVE'))
        put(a + '_ATTACK', show(pic, *attack) + go(a + '_MOVE'))
        put(a + '_DAMAGE', show(pic, (20, 0)) + go(a + '_MOVE'))
        put(a + '_DIE', show(pic, *((8, k) for k in dies), '_RLMAHansDie', (1, dead)))
    # the Angel: up to three sparks, then out of breath: now he can't fire back
    a = 'moaCACODEMON'
    throw = [(9, 3), fire(SPARK), (17, 4), (9, 3)]
    breath = [fire(TIRED), (34, 5), (34, 6)]
    put(a + '_MOVE', show('Angel', *((8, k) for k in (0, 1, 2, 1))) + go(a + '_MOVE'))
    put(a + '_ATTACK', show('Angel', '_RLMASetState mosANGEL_HOLD', *throw, '_RLMAMaybe moaANGEL_STOP', *throw, '_RLMAMaybe moaANGEL_STOP', *throw,
                            '_RLMASetData modCacoDemonHard', *breath * 3, (34, 5)) +
        'moaANGEL_STOP\n' + show('Angel', '_RLMASetState mosCACODEMON_SOFT') + go(a + '_MOVE'))
    put(a + '_DAMAGE', show('Angel', (20, 0)) + go(a + '_MOVE'))
    put(a + '_DIE', show('Angel', '_RLMASafe', *((9, k) for k in range(7, 14)), (110, 14), '_RLMASpiderDemonDie', (1, 14)))
    # the Spectres
    a = 'moaLOSTSOUL'
    put(a + '_MOVE', show('Spectre', *((9, k) for k in range(4))) + go(a + '_MOVE'))
    put(a + '_ATTACK', show('Spectre', (6, 0), (6, 1), fire('_RLEAFight'), (6, 2), (6, 3)) + go(a + '_MOVE'))
    put(a + '_DAMAGE', show('Spectre', (8, 0)) + go(a + '_MOVE'))
    put(a + '_DIE', show('Spectre', (9, 4), (9, 5), (9, 6), '_RLMASpectreGone mosSPECTRE_GONE', (100, 7), (100, 7), (GONE - 200, 7)) +
        'moaSPECTRE_BACK\n' + show('Spectre', (20, 7), '_RLMASpectreWake moaSPECTRE_BACK mosLOSTSOUL_MOVE') + go(a + '_MOVE') +
        'mosSPECTRE_GONE\n\tdc.w\t<_RLMSHalt\nmosANGEL_HOLD\n\tdc.w\t<_RLMSD2Count\n\tdc.b\t8\n\tdc.w\t<_RLMSWait\n\tdc.w\t<_RLMSQEnemyTargetA\n'
        '\tdc.w\t<_RLMSState,<mosANGEL_HOLD\n')
    put('moaREVMISSILE_DIE', show('Missile', (6, 1), (6, 2), '_RLMAProjectileDie', (1, 3)))
    put('moaFIREBALL2_MOVE', show('Spark', *((5, k) for k in range(4))) + go('moaFIREBALL2_MOVE'))
    put('moaFIREBALL2_DIE', show('Spark', (2, 3), '_RLMAProjectileDie', (1, 3)))
    # a Spectre moans once, when he sees BJ; a guard may shout again and again
    old = '<_RLMSEnemySleep,<moaLOSTSOUL_MOVE,<mosLOSTSOUL_MOVE\n'
    assert t.count(old) == 1
    t = t.replace(old, old.replace('mosLOSTSOUL_MOVE', 'mosLOSTSOUL_AWAKE'))
    i, j = t.index('\nmosLOSTSOUL_MOVE\n'), t.index('\nmoaLOSTSOUL_SLEEP\n')
    part = t[i:j]
    assert part.count('<_RLMSQEnemyTarget\n') == 1
    return t[:i] + '\nmosLOSTSOUL_AWAKE\n\tdc.w\t<_RLMSEnemyAwake\n\tdc.w\t<_RLMSWait' + part.replace('<_RLMSQEnemyTarget\n', '<_RLMSQEnemyTargetA\n') + t[j:]


ROUTINES = """
;
;	* * * * * * *       SPEAR OF DESTINY       * * * * * * *
;
;	>>>   A SPECTRE IS GONE FOR NOW: NOBODY HITS OR TOUCHES HIM. DATA: STATE   <<<
;
_RLMASpectreGone
	from	rObj
	add	#rloFlags
	ldw	(r0)
	move	r1,#(rlpfSolid|rlpfTarget)
	bic	r1
	sbk
;
;	>>>   GO TO ANOTHER STATE AT ONCE. DATA: STATE   <<<
;
_RLMASetState
	getb
	inc	r14
	move	r1,#rloState
	with	r1
	add	rObj
	getbh
	inc	r14
	stw	(r1)
	dec	r1				; StateCount
	sub	r0
	stb	(r1)				; (two bytes: not behind the jump)
	jmp	r11
	nop
;
;	>>>   OTHER DATA FOR HIM. DATA: MOBJDATA   <<<
;
_RLMASetData
	getb
	inc	r14
	move	r1,#rloMData
	with	r1
	add	rObj
	getbh
	inc	r14
	jmp	r11
	stw	(r1)
;
;	>>>   HALF THE TIME: ANOTHER ANIMATION. DATA: ANIMATION   <<<
;
_RLMAMaybe
	move	r1,#<RandomNumI
	ldb	(r1)
	lsr
	lsr
	bcc	_RLMAMaybe2
	nop
	inc	r14
	inc	r14
	jmp	r11
	nop
_RLMAMaybe2
	getb
	inc	r14
	to	r14
	getbh
	jmp	r11
	nop
;
;	>>>   THE LAST ENEMY FALLS: NOBODY HURTS THE PLAYER NOW   <<<
;
_RLMASafe
	sub	r0
	dec	r0
	move	r1,#<CheatGod
	jmp	r11
	stw	(r1)
;
;	>>>   A SPECTRE RISES AGAIN. DATA: ANIMATION IF THE PLAYER IS TOO NEAR, STATE   <<<
;
_RLMASpectreWake
	move	r4,(<MPPlayerObject)
	with	r4
	add	#(rloX+2)
	from	rObj
	to	r3
	add	#(rloX+2)
	to	r1
	ldw	(r3)
	ldw	(r4)
	sub	r1
	bpl	_RLMASW200
	nop
	not
	inc	r0
_RLMASW200
	move	r2,#64
	sub	r2
	bpl	_RLMASW400			; Far enough
	nop
	with	r3
	add	#(rloY-rloX)
	with	r4
	add	#(rloY-rloX)
	to	r1
	ldw	(r3)
	ldw	(r4)
	sub	r1
	bpl	_RLMASW300
	nop
	not
	inc	r0
_RLMASW300
	sub	r2
	bmi	_RLMAMaybe2			; He would be stuck in him
	nop
_RLMASW400
	inc	r14
	inc	r14
	move	r2,r14
	move	r1,(<SkillLevel)
	with	r1
	add	r1
	move	r0,#<_SpectreHealth
	to	r14
	add	r1
	getb
	inc	r14
	getbh
	move	r1,#rloHealth
	with	r1
	add	rObj
	stw	(r1)
	from	rObj
	add	#rloFlags
	ldw	(r0)
	move	r1,#(rlpfSolid|rlpfTarget)
	or	r1
	sbk
	move	r14,r2
	iwt	r15,#<_RLMASetState
	nop
"""
BREATH = """;
;	>>>   THE ANGEL IS OUT OF BREATH (Spear of Destiny)   <<<
;
_RLEATired
	move	r1,#rlmodAttackCloseSound
	iwt	r15,#<_RLEA5000
	nop
"""


def bosses(now, once, save):
    save('objdata3.a', animations(now('objdata3.a')))
    save('rlmobjects2.a', now('rlmobjects2.a').rstrip('\n') + '\n' + ROUTINES)
    # (at the end: the jump before "LAUNCH MISSILE" needs that routine's first byte in its delay slot)
    save('rlenemies5.a', now('rlenemies5.a').rstrip('\n') + '\n' + BREATH)
    # the Spectres come back: they don't count for the kills
    k = '\tdc.w\t(rlodfImage|rlodfKill)\t; Demon\n\tdc.b\toddLostSoul\n'
    save('objdata.a', once(now('objdata.a'), k, k.replace('|rlodfKill', '')))


# ---- the Spear
PICKUP = """;
;	* * * * * * *       BOX OF AMMO: 25 BULLETS       * * * * * * *
;
_IWolfBox
	move	r4,#25
	iwt	r15,#<_IClip2
	nop
;
;	* * * * * * *       THE SPEAR OF DESTINY: ON TO FLOOR 21       * * * * * * *
;
_ISpear
	move	r0,#11
	move	(<ExitLevel),r0
	iwt	r15,#<_RM7XY1000
	nop
"""


# From the Spear to floor 21 the last picture stays on screen (as in the original). The IRQs that frame it are off while the
# floor is loaded, so HDMA channel 7 blanks the lines above and below it; nothing may write to the video memory meanwhile.
HOLD = """
;
;	* * * * * * *       THE SPEAR: HOLD THE PICTURE WHILE FLOOR 21 IS LOADED       * * * * * * *
;
	dbr	?
	dpr	0
_SpearHold
	mode	'a!'
SPH200
	lda	_SLHV				; Wait for the Picture's last Line
	lda	_STAT78
	lda	_OPVCT
	cmp	#(RLVIntBottom+1)
	bcc	SPH200
	lda	#$80
	sta	INIDISP
SPH300
	bit	_HVBJOY				; Wait for VBlank
	bpl	SPH300
	bit	_TIMEUP				; Clear IRQ Flag
SPH400
	mode	'aX!'
	stz	DMA7INC				; HDMA, 1 Byte
	stz	DMA7DEST			; INIDISP
	ldx	#<_SpearTable
	stx	DMA7A1L
	lda	#^_SpearTable
	sta	DMA7A1B
	lda	#(1<<7)
	sta	HDMAEN
	rtl
;
_SpearDMA
	mode	'A!'
	lda	SpearNow
	bne	SPD200
	jml	_RLInitDMA
SPD200
	mode	'a!'
SPD300
	bit	_HVBJOY				; Between two Pictures
	bmi	SPD300
SPD400
	bit	_HVBJOY
	bpl	SPD400
	jsl	_RLInitDMA
	bra	SPH400
;
;	Before the new Song: let the Spear's Sound finish
;
_SpearWait
	mode	'AX!'
	lda	SpearNow
	beq	SPW900
	lda	#(RLMaxCutSprOAMs*4)		; The old Weapon is still on Screen
	sta	WeaponOAMBytesOld
	ldy	#WAIT1
	jsr	SPW500
	lda	#DCOM_FADE_AND_STOP		; Fade out Music
	ldy	#$0401
	jsl	_SendDriverCommandL
	mode	'AX!'
	ldy	#WAIT2
	jsr	SPW500
SPW900
	rtl
;
SPW500
	mode	'a!'
SPW600
	bit	_HVBJOY
	bmi	SPW600
SPW700
	bit	_HVBJOY
	bpl	SPW700
	dey
	bne	SPW600
	mode	'AX!'
	rts
"""


def hold(now, once, save):
    skip = "\tlda\tSpearNow\t\t\t; (the Picture stays)\n\tbne\t%s\n"
    t = now('rlinit.a')
    t = once(t, "\tinclude\txfer.i\n", "\tinclude\txfer.i\n\tinclude\tmusic.i\n\n\tpublic\t_SpearHold\n\tpublic\t_SpearWait\n")
    t = once(t, "\tjsr\t_RLInitPPU\t\t\t; Initialize PPU\n", "\tmode\t'A!'\n" + skip % '_RLInit200' +
             "\tjsr\t_RLInitPPU\t\t\t; Initialize PPU\n_RLInit200\n")
    t = once(t, "\tjsl\t_RLInitDMA\t", "\tjsl\t_SpearDMA\t")
    a = t.index('\tlda\t#vmMAP2\n')
    b = t.index('\tsta\tMDMAEN\n', a) + len('\tsta\tMDMAEN\n')
    t = t[:a] + skip % '_RLIVM400' + t[a:b] + '_RLIVM400\n' + t[b:]
    a = t.index('\tldx\t#1\t\t\t\t; Enable/Start Channel#0\n', t.index('\n_RLInitOAM\n'))
    b = t.index('\tstx\tMDMAEN\n', a) + len('\tstx\tMDMAEN\n')
    t = t[:a] + skip % '_RIO400' + t[a:b] + '_RIO400\n' + t[b:]
    a = t.index("\tmode\t'a!'\n", t.index('\n_RLInitView\n'))
    b = t.index('\tsta\tView\n', a) + len('\tsta\tView\n')
    t = t[:a] + "\tmode\t'A!'\n" + skip % '_RLInitView200' + t[a:b] + '_RLInitView200\n' + t[b:]
    save('rlinit.a', t.rstrip('\n') + '\n' + HOLD.replace('WAIT1', '50').replace('WAIT2', '16'))
    t = now('rlstatus.a')
    k = "\tmode\t'a!'\n\tldx\t#<StatusBarXFer"
    save('rlstatus.a', once(t, k, "\tlda\tSpearNow\t\t\t; (the Picture stays)\n\tbeq\t_RISB300\n\trtl\n_RISB300\n" + k))
    t = now('rllevels.a')
    k = '\tlda\t_MDSong\t\t\t\t; Load Level Song\n'
    save('rllevels.a', once(t, k, "\tjsl\t_SpearWait\n\tmode\t'AX!'\n" + k))
    # the first new picture: the IRQs frame it again
    t = now('rlgsu.a')
    k = '\tbpl\t_RLInitGSU3B\n'
    save('rlgsu.a', once(t, k, k + """	lda	SpearNow
	beq	_RLInitGSU3C
	stz	SpearNow
	stz	HDMAEN
	lda	#$80
	sta	INIDISP
	lda	#%00000001			; Channel 7 as before
	sta	DMA7INC
	lda	#<VMDATAL
	sta	DMA7DEST
	lda	#$7f
	sta	DMA7A1B
""").rstrip('\n') + """

;
;	>>>   LINES ABOVE THE PICTURE, THE PICTURE, BELOW IT   <<<
;
	public	_SpearTable
_SpearTable
	dc.b	RLVIntTop,$80,127,$0f,(RLVIntBottom-RLVIntTop-127),$0f,1,$80,0
""")


def spear(W, now, once, save):
    here, there = W.MAPS.index(18) if 18 in W.MAPS else 99, W.MAPS.index(21) if 21 in W.MAPS else 99
    _, w, h, _, objs = W.dos_map(18)
    at = objs.index(74)
    x, y = -32 * w + 64 * (at % w) + 32, 32 * h - 64 * (at // w) - 32
    k = ';\n;\t* * * * * * *       SHELLS       * * * * * * *\n'
    save('rlmove8.a', once(now('rlmove8.a'), k, PICKUP + k))
    k = '\nVarsEnd\n'
    save('rlram1.a', once(now('rlram1.a'), k, k + "SpearNow\t\tds.w\t1\t\t; 1: BJ comes from the Spear\nSpearX\t\t\tds.w\t1\n"
                          "SpearY\t\t\tds.w\t1\nSpearA\t\t\tds.w\t1\n"))
    t = now('rage.a')
    t = once(t, '\nRAGE4000\n', '\nRAGE4000\n\tstz\tSpearNow\n')
    for k in ('RAGE9200 ;RAGE7820\t; RAGE9200\n', 'RAGE9200\n\tendif\n'):                             # (too far for a branch now)
        t = once(t, '\tbeq\t' + k, '\tbeq\tRAGE7840' + k[8:])
    t = once(t, '\tbeq\tRAGE7840\n\tendif\n', '\tbeq\tRAGE7840\n\tbra\tRAGE7900\nRAGE7840\n\tjmp\tRAGE9200\n\tendif\n')
    t = once(t, '\tstz\t_PlayerKeys\t\t\t; No Keys\n', """	lda	SpearNow			; (from the Spear on nothing changes)
	bne	RAGE5050
	stz	_PlayerKeys			; No Keys
RAGE5050
""")
    t = once(t, '\nRAGE7900\n', """
RAGE7900
	mode	'A!'
	lda	SpearNow			; Has he taken the Spear? Then he stands next to it
	beq	RAGE7950
	lda	PlayerObject+rloX+2
	sta	SpearX
	lda	PlayerObject+rloY+2
	sta	SpearY
	lda	PlayerObject+rloAngle
	sta	SpearA
RAGE7950
""")
    t = once(t, "\tjsl\t_RLInitLevel\t\t\t; Initialize RLLevel\n", """	jsl	_RLInitLevel			; Initialize RLLevel
	mode	'A!'
	lda	SpearNow
	beq	RAGE5160
	lda	SpearX
	sta	PlayerObject+rloX+2
	lda	SpearY
	sta	PlayerObject+rloY+2
	lda	SpearA
	sta	PlayerObject+rloAngle
RAGE5160
""")
    a = t.index('ContLevelI\t')
    a = t.index('\n', a) + 1
    b = t.index('\n', a)
    t = t[:a] + '\tdc.b\t' + ','.join(str(int(k == there)) for k in range(31)) + t[b:]
    save('rage.a', t)
    hold(now, once, save)
    # the picture stands still while its sound plays and the next floor is loaded
    t = now('rlmain.a')
    k = '\tjsr\t_RLSwapRLXVars\t\t\t; Swap Initial RL Transfer Variables\n'
    save('rlmain.a', once(t, k, k + """	lda	SpearNow			; The Weapon is up already
	beq	_RLMain500
	lda	#0
	sta	WeaponYOffset
_RLMain500
"""))
    save('rlmain.a', once(now('rlmain.a'), "\tbne\t_RLMain80100\t\t\t; No, Still Running\n;\n", f"""	bne	_RLMain80100			; No, Still Running
;
	lda	Level				; The Spear?
	cmp	#{here}
	bne	_RLMain80180
	lda	!(ExitLevel+RLSNESGSUXVarsO)
	cmp	#11
	bne	_RLMain80180
	lda	#1
	sta	SpearNow
	mode	'ax!'
	ldx	#12				; The last Picture is still on its Way
_RLMain80150
	lda	VBlankCount			; Just after the Top IRQ
_RLMain80160
	cmp	VBlankCount
	beq	_RLMain80160
	dex
	bne	_RLMain80150
	sei					; No more IRQs
	lda	#$01
	sta	NMITIMEN
	mode	'A!'
	stz	sfxSFR				; Halt GSU
_RLMain80170
	lda	sfxSFR
	and	#%0000000000100000
	bne	_RLMain80170
	jml	_SpearHold
_RLMain80180
	mode	'A'
"""))


# ---- around the game
BIG = {5: ('TRANS', 'GROSSE', 'DEFEATED!'), 10: ('BARNACLE', 'WILHELM', 'DEFEATED!'), 16: ('UBERMUTANT', 'DEFEATED!', ''),
       19: ('SECRET TUNNEL', 'AREA', 'COMPLETED!'), 20: ('SECRET CASTLE', 'AREA', 'COMPLETED!')}         # no ratios, 15000 points
PAGES = (81, 83, 83, 84, 85, 86, 89, 82)                                    # (without the distributor and the testers)


def big_floors(S, art):
    """The tally after a boss or a secret floor"""
    c = S.Canvas(art, S.TEAL)
    c.pic(S.P['bj'], 80, 8, (20, 0, 104, 88))
    c.px = c.rgb()
    S.lettering(art, c, '15000 BONUS!', 34, 184)
    s = S.Screen(c.px, 0, S.Layer(art))
    words = []
    for lines in BIG.values():
        c = S.Canvas(art, None, S.WIDE - 16, 64)        # (ScrTimes takes a size up to 255)
        for k, text in enumerate(lines):
            x = (S.WIDE - 16 - 16 * len(text)) // 2
            for i, ch in enumerate(text):
                if ch != ' ':
                    c.pic(S.big_letter(ch), x + 16 * i, 20 * k)
        words.append(c)
    S.fewer(art, words)
    s.element(256, 8, 112, [(c, lambda x, y: 2) for c in words], 'ScrNum')
    return s


LEAD = 10                                           # from one line of the story to the next


def story(S, art):
    """The first ending page: the photo, and its words on a dark panel. The letters are the picture's own, not made
    smaller: each word is cut out and the lines are broken anew for the narrower screen."""
    c = S.water(art)
    c.window(2, 97, 252, 121)
    out = c.rgb()
    photo = S.smaller([r[94:226] for r in S.with_table(art, (81,), 81 + 73)[3:94]], 96, 92)
    for y in range(92):
        out[y + 3][80:176] = photo[y]
    p, table = art.pic(81), art.chunk(81 + 73)
    ink = [[min(table[3 * v], table[3 * v + 1]) > 40 and table[3 * v + 2] < 40 for v in r] for r in p]
    ink[:97] = [[False] * 320 for _ in range(97)]
    rows = [y for y in range(97, 200) if any(ink[y])]
    lines, words = [], [[]]
    for y in rows:                                          # lines of text, 9 rows each; a wider gap begins a paragraph
        if not lines or y > lines[-1] + 8:
            if lines and y > lines[-1] + 12:
                words.append([])
            lines.append(y)
            x, gap, start = 0, 9, None
            for x in range(321):
                if x < 320 and any(ink[y + k][x] for k in range(9) if y + k < 200):
                    if gap > 1:
                        if start is not None:
                            words[-1].append((start, last + 1, y))
                        start = x
                    gap, last = 0, x
                else:
                    gap += 1
            words[-1].append((start, last + 1, y))
    y = 100
    for part in words:
        x, n = 7, 0
        for x0, x1, top in part:
            n += 1
            if x + x1 - x0 > 250 or part is words[-1] and n == len(part) - 4:       # "May it never rise again."
                x, y = 7, y + LEAD
            for shade in (1, 0):
                for k in range(9):
                    for i in range(x0, x1):
                        if top + k < 200 and y + k + shade < 224 and ink[top + k][i]:
                            out[y + k + shade][x + i - x0 + shade] = (0, 0, 0) if shade else (252, 252, 84)
            x += x1 - x0 + 4
        y += LEAD + 4
    return out


def the_end(S, art):
    """Its big letters in the water, like the picture's"""
    from PIL import Image, ImageFilter
    a, b = art.pic(82), art.pic(S.BACKDROP)
    grey = [[sum(art.pal[v]) for v in r] for r in a], [[sum(art.pal[v]) for v in r] for r in b]
    im = Image.new('L', (320, 200))
    im.putdata([255 if m < n else 0 for p, q in zip(*grey) for m, n in zip(p, q)])
    im = im.filter(ImageFilter.MedianFilter(5)).resize((S.WIDE, S.HIGH), Image.BILINEAR)
    m = list(im.getdata())
    return [[tuple(round(v * .5) for v in c) if m[y * S.WIDE + x] > 127 else c for x, c in enumerate(r)] for y, r in enumerate(S.water(art).rgb())]


def endings(S, art):
    """The last pages, the words of one from the player's program"""
    import wolf_data as W
    words = next(d[d.index(b'We owe you a'):][:400] for d in W.programs() if b'We owe you a' in d).split(b'\0')
    words = [w.decode('latin-1') for w in words if w][:4]
    out, two = {}, []
    for n, p in enumerate(PAGES):
        px = S.smaller(S.with_table(art, (p,), p + 73))
        if p == 81:
            px = story(S, art)
        elif p == 82:
            px = the_end(S, art)
        elif p == 83:
            lines, c = [], S.Canvas(art, None)
            for sentence in re.split(r'(?<!Mr)(?<=\.) ', ' '.join(' '.join(words[2:4] if two else words[:2]).split())):
                rows = [textwrap.wrap(sentence, k) for k in range(12, 35)]          # as few lines as it takes, all about as long
                lines += next(r for r in rows if len(r) == len(rows[-1]))
            for k, text in enumerate(lines):
                c.text(text, S.WIDE // 2, 219 - 11 * (len(lines) - k), 1, S.SMALL, True)
            px = [[(252, 252, 252) if v else b for v, b in zip(r, q)] for r, q in zip(c.px, px)]
        s = out[f'End1{n + 1}'] = S.Screen(px, tiles=True)
        if p == 83:
            two.append(s)
    for k, s in enumerate(two):                                             # the same picture twice: the same palettes, most of it stored once
        s.mates, s.which = two, k
    return out


def tables(W):
    big = list(BIG)
    return 'ScrFloors\t\t\t\t\t; floor number, 1: the last one\n' + ''.join(f'\tdc.b\t{n},{int(n == 21)}\n' for n in W.MAPS) + \
        'ScrBig\t\t\t\t\t\t; 1 + its words, if it gets no ratios\n' + ''.join(f'\tdc.w\t{big.index(n) + 1 if n in big else 0}\n' for n in W.MAPS)


def menus(t, once):
    """wolfscr.a: no episodes, nothing to read, floors with two digits"""
    t = once(t, '\tbeq\tWMN320\n\tdec\ta\n\tbeq\tWMN305\n', '\tbeq\tWMN320\n')
    i, j = t.index('WMN305\n\tldx'), t.index('WMN310\n\tjsr')
    t = t[:i] + t[j:]
    i, j = t.index('WMN400\n\tstz\tMenuItem\n'), t.index(';\n;\t>>>   NEW GAME: SKILL')
    t = t[:i] + 'WMN400\n\tstz\tScrFirst\n\tbra\tWMN510\n' + t[j:]
    t = once(t, '\tsta\tScrFirst\n\tlda\t#2\n\tsta\tMenuItem\n\tlda\t#sidSkill\n', '\tsta\tScrFirst\nWMN510\n\tlda\t#2\n\tsta\tMenuItem\n\tlda\t#sidSkill\n')
    t = once(t, '\tlda\tScrFirst\n\tsta\tMenuItem\n\tbra\tWMN410\n', '\tjmp\tWMN100\n')
    t = once(t, '\tstz\tScrNum+2\n\tlda\t#1\nSCR200\n', '\tphx\n\tldy\t#10\n\tjsr\tScrDivide\n\tstx\tScrNum+2\n\tplx\nSCR200\n')
    t = once(t, "Score\n\tmode\t'AX!'\n", """Score
	mode	'AX!'
	lda	ScrLevel			; A Boss or a secret Floor?
	asl	a
	tax
	lda	>ScrBig,x
	beq	SCR100
	dec	a
	pha
	lda	#sidBig
	jsr	ScrLoad
	lda	#songTally
	jsr	ScrMusic
	pla
	sta	ScrNum
	lda	#150
	sta	ScrNow
	jsr	ScrDraw
	jsl	FadeScreenOn
	mode	'AX!'
	lda	JOY1
	sta	MenuJoyOld
	jmp	SCR700
SCR100
""")
    t = once(t, "\tlda\t#3\t\t\t\t; Mode3: BG1 256 Colours, BG2 16\n\tsta\tBGMODE\n", """	lda	#3				; Mode3: BG1 256 Colours, BG2 16
	xba
	lda	2,s				; Mode1 for a Picture of 16 Colour Tiles
	beq	SLD200
	lda	#1
	bra	SLD220
SLD200
	xba
SLD220
	sta	BGMODE
""")
    # from the Spear straight on: only the song changes
    return once(t, "WolfPsyched\n\tmode\t'AX!'\n", """WolfPsyched
	mode	'AX!'
	lda	SpearNow
	beq	PSY100
	rtl
PSY100
""")
