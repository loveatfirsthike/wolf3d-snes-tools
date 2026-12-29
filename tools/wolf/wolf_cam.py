#!/usr/bin/env python3
"""The death cam: when the last boss of an episode has fallen, "LET'S SEE THAT AGAIN!", and he falls once more.

The boss's death animation goes on after the fall: the message appears, the view turns to him and glides up to about two
tiles (the gun is down and the controls are off), he stands again, falls slowly, and the floor ends.

BJ's victory: behind the last door of episode 1 the view swings around and glides back; BJ comes running, jumps, and the
floor ends. He waits there from the start (wolf_wad.py: thing 71), hidden, in the place of an unused Doom monster.
Run after wolf_play.py and wolf_sfx.py."""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import wolf_data as W                                                      # noqa: E402
from wolf_engine import once, save                                         # noqa: E402
from wolf_play import now                                                  # noqa: E402

NEAR = 112                                                                 # how close the view comes
BOSSES = (('SPIDERDEMON', 'SpiderDemon', 4), ('REVENANT', 'Revenant', 3))  # Hitler, Dr. Schabbs: pictures of the fall
if W.SPEAR:                                                                # Spear of Destiny shows nothing twice
    BOSSES = ()
if W.NOCTURNAL:                                                            # General Fettgesicht, Otto Giftmacher
    BOSSES = (('CYBERDEMON', 'CyberDemon', 5), ('REVENANT', 'Revenant', 3))

BJ_AWAY, BJ_RUNS = 250, 125                                                # how far the view glides back; frames he runs

CAM = f"""
;
;	* * * * * * *       DEATH CAM (Wolfenstein)       * * * * * * *
;
;	(DeathCam) = Boss, Bit 0: only just begun
;
_RLDeathCam
	move	r2,(<DeathCam)
	move	r0,#1
	and	r2
	beq	_RLDC200
	nop
	with	r2
	bic	#1
	move	(<DeathCam),r2
	sub	r0				; No AutoMap
	move	(<AutoMapMode),r0
	dec	r0				; Nobody hurts the Player now
	move	r1,#<CheatGod
	stw	(r1)
	link	#4				; The Gun goes down
	iwt	r15,#<_RLDropWeapon
	nop
_RLDC200
	move	r12,(<DeathCam)
	move	r10,(<MPPlayerObject)
	from	r10				; DeltaX
	to	r1
	add	#(rloX+2)
	to	r1
	ldw	(r1)
	from	r12
;	to	r0
	add	#(rloX+2)
;	to	r0
	ldw	(r0)
	to	r7
	sub	r1
	from	r10				; DeltaY
	to	r1
	add	#(rloY+2)
	to	r1
	ldw	(r1)
	from	r12
;	to	r0
	add	#(rloY+2)
;	to	r0
	ldw	(r0)
	to	r8
	sub	r1
	link	#4				; Turn to him, a Quarter of the Way each Time
	iwt	r15,#<_RLGetAngle
	nop
	move	r1,#rloAngle
	with	r1
	add	r10
	to	r2
	ldw	(r1)
;	with	r0
	sub	r2
	asr
	asr
	add	r2
	bic	#1
	stw	(r1)
	from	r12				; BJ himself? Glide away from him
	add	#rloType
	ldb	(r0)
	move	r1,#otPainElemental
	sub	r1
	bne	_RLDC250
	nop
	move	r0,(<BJView)
	from	r10
	to	r1
	add	#(rloY+2)
	to	r1
	ldw	(r1)
	to	r8
	sub	r1
	iwt	r15,#<_RLDC400
	nop
_RLDC250
	moves	r0,r7				; Distance
	bpl	_RLDC300
	nop
	not
	inc	r0
_RLDC300
	moves	r1,r8
	bpl	_RLDC320
	nop
	with	r1
	not
	inc	r1
_RLDC320
	cmp	r1
	bge	_RLDC340
	nop
	move	r0,r1
_RLDC340
	move	r1,#{NEAR}
	sub	r1
	bpl	_RLDC400
	nop
	sub	r0				; There: stop
	move	r7,r0
	move	r8,r0
_RLDC400
	move	r1,#rloVX			; Velocity: 1/16 of the Way, 1/8 if near
	with	r1
	add	r10
	move	r2,#{512 - NEAR}
	cmp	r2
	move	r0,#4
	bge	_RLDC420
	nop
	inc	r0
_RLDC420
	with	r7
	add	r7
	with	r8
	add	r8
	dec	r0
	bne	_RLDC420
	nop
	from	r7
	stw	(r1)
	inc	r1
	inc	r1
	from	r8
	stw	(r1)
	iwt	r15,#<_RLP20000
	nop
"""

BJ = f'''
;
;	* * * * * * *       BJ HAS MADE IT (Wolfenstein)       * * * * * * *
;
;	Over the Line behind the last Door: look back at him
;
_RLBJExit
	move	r0,(<DeathCam)			; Already
	moves	r0,r0
	bne	_RLBJE900
	nop
	move	r1,#<_RLMObjects
	move	r2,#MaxRLMObjects
	move	r3,#rloSize
	move	r6,#otPainElemental
_RLBJE200
	from	r1
	add	#rloType
	ldb	(r0)
	sub	r6
	beq	_RLBJE400
	nop
	with	r1
	add	r3
	dec	r2
	bne	_RLBJE200
	nop
	iwt	r15,#<_GExit2			; No BJ here
	nop
_RLBJE400
	from	r1
	to	r2
	add	#rloFlags
	ldb	(r2)				; Show him
	move	r3,#rlpfActive
	or	r3
	stb	(r2)
	from	r1
	to	r2
	add	#(rloY+2)
	ldw	(r2)				; The View goes there
	iwt	r3,#{BJ_AWAY}
	add	r3
	move	(<BJView),r0
	with	r2
	add	#(rloAngle-(rloY+2))
	move	r0,#$4000
	stw	(r2)
	with	r2
	add	#(rloAnim-rloAngle)
	move	r0,#<moaPAINELEMENTAL_MOVE
	stw	(r2)
	inc	r2
	inc	r2
	sub	r0
	stb	(r2)
	inc	r2
	move	r0,#30
	stb	(r2)
	inc	r2
	move	r0,#<mosPAINELEMENTAL_MOVE
	stw	(r2)
	with	r2
	add	#(rloTDistance-rloState)
	iwt	r0,#1000
	stw	(r2)
	from	r1
	add	#1
	move	(<DeathCam),r0
_RLBJE900
	iwt	r15,#<_RM7XY1000
	nop
'''
STATES = f'''mosPAINELEMENTAL_SLEEP0
mosPAINELEMENTAL_DAMAGE
	dc.w	<_RLMSHalt
moaPAINELEMENTAL_SLEEP
	dc.b	120
	dc.b	(inBJRun+0)
	dc.b	$80
	dc.w	<moaPAINELEMENTAL_SLEEP

mosPAINELEMENTAL_MOVE
	dc.w	<_RLMSWait
	dc.w	<_RLMSD2Count
	dc.b	{BJ_RUNS}
	dc.w	<_RLMSQEnemyMove
	dc.w	<_RLMSEnemyAnimState,<moaPAINELEMENTAL_JUMP,<mosPAINELEMENTAL_JUMP
mosPAINELEMENTAL_JUMP
	dc.w	<_RLMSD2Count
	dc.b	20
	dc.w	<_RLMSWait
	dc.w	<_RLMSEnemyAwake
	dc.w	<_RLMSHalt
moaPAINELEMENTAL_MOVE
''' + ''.join(f'\tdc.b\t6\n\tdc.b\t(inBJRun+{k})\n' for k in range(4)) + '''	dc.b	$80
	dc.w	<moaPAINELEMENTAL_MOVE
moaPAINELEMENTAL_JUMP
''' + ''.join(f'\tdc.b\t{n}\n\tdc.b\t(inBJJump+{k})\n' for k, n in ((0, 7), (1, 7), (2, 7), (3, 110), (3, 60))) + '''	dc.b	$81
	dc.w	<_RLMASpiderDemonDie
	dc.b	1
	dc.b	(inBJJump+3)


'''


def victory():
    t = now('rlram7.a')
    save('rlram7.a', once(t, '\n\n\nRAM7BEnd\n', '\nBJView\t\t\tds.w\t1\t\t; Wolfenstein: Y the View glides to\n\n\nRAM7BEnd\n'))
    if W.SPEAR:
        return
    t = now('rlmove7.a')
    save('rlmove7.a', once(t.rstrip('\n') + '\n', '\n_GExit\n', '\n_GExit\n\tiwt\tr15,#<_RLBJExit\n\tnop\n_GExit2\n') + BJ)
    t = now('objdata3.a')
    i = t.index('mosPAINELEMENTAL_SLEEP\n')
    j = t.index(';\n;\t* * * * * * *', i)
    save('objdata3.a', t[:i] + STATES + t[j:])
    t = now('objdata.a')
    save('objdata.a', once(t, '\tdc.w\t(rlodfImage|rlodfKill)\t\t\t; PainElemental (Doom II)', '\tdc.w\t(rlodfImage)\t\t\t\t; BJ'))
    t = now('objdata2.a')
    i = t.index('\nmodPainElemental\n')
    save('objdata2.a', t[:i] + t[i:].replace('\tdc.w\t<_RLMVCacoDemon\n', '\tdc.w\t<_RLMV8\n', 1))
    t = now('rlobjects.a')                                                  # he waits unseen, and nobody bumps into him
    save('rlobjects.a', once(t, '\tsta\tTemp+4\n', '''	sta	Temp+4
	and	#$ff00
	cmp	#(otPainElemental<<8)
	bne	_RILO2650
	ora	#rlpfMovable
	sta	Temp+4
_RILO2650
'''))


def main():
    t = now('rlram7.a')
    save('rlram7.a', once(t, '; to get SNES from GSU\n', '; to get SNES from GSU\nDeathCam\t\tds.w\t1\t\t; Wolfenstein: the Boss to look at\n'))
    t = now('rlplayer.a')
    save('rlplayer.a', once(t, '\tsta\tPlayerDeadOld\n', '\tsta\tPlayerDeadOld\n\tsta\tDeathCam\n'))
    t = now('rlplayer2.a')
    t = once(t, '\n_RLP1000\n', '\n_RLP1000\n\tmove\tr0,(<DeathCam)\t\t\t; Death Cam?\n\tmoves\tr0,r0\n\tbeq\t_RLP1100\n\tnop\n'
                                '\tiwt\tr15,#<_RLDeathCam\n\tnop\n_RLP1100\n')
    save('rlplayer2.a', t.rstrip('\n') + '\n' + CAM)
    t = now('rlweapons2.a')
    save('rlweapons2.a', once(t, '\n_RLRaiseWeapon\n', '\n_RLRaiseWeapon\n\tmove\tr0,(<DeathCam)\t\t\t; Not in the Death Cam\n\tmoves\tr0,r0\n'
                                                       '\tbne\t_RLRW900\n\tnop\n'))
    t = now('rlmsg.a')
    save('rlmsg.a', t.rstrip('\n') + "\nDEATHCAMMSGA\tdc.b\t\"LET'S SEE\",0\nDEATHCAMMSGB\tdc.b\t' THAT AGA',0\nDEATHCAMMSGC\tdc.b\t'IN!',0\n")
    t = now('rlmobjects2.a')
    save('rlmobjects2.a', once(t, ';\n;\t>>>   HITLER CLIMBS OUT', """;
;	>>>   LET'S SEE THAT AGAIN! (Wolfenstein)   <<<
;
_RLMADeathCam
	from	rObj
	to	r1
	add	#1
	move	(<DeathCam),r1
	dec	r1				; He stays dead (his State would end before the Show does)
	move	r0,#rloState
	with	r1
	add	r0
	move	r0,#<mosDEATHCAM
	stw	(r1)
	move	r0,#<DeathCamMsgA
	move	(<MsgDataA),r0
	move	r0,#<DeathCamMsgB
	move	(<MsgDataB),r0
	move	r0,#<DeathCamMsgC
	move	(<MsgDataC),r0
	move	r0,#(3*60)
	move	(<MsgCount),r0
	jmp	r11
	nop
;
;	>>>   HITLER CLIMBS OUT"""))
    t = now('objdata3.a')
    for name, picture, falls in BOSSES:
        i = t.index(f'\nmoa{name}_DIE\n')
        j = t.index('\tdc.b\t$81', i)
        last = f'\tdc.b\t(in{picture}Die+{falls - 1})\n'
        a, b = t[i:j], '\tdc.b\t$81\n\tdc.w\t<_RLMADeathCam\n' + f'\tdc.b\t100\n{last}' * 2 + f'\tdc.b\t50\n\tdc.b\t(in{picture}Walk+0)\n' + \
            ''.join(f'\tdc.b\t16\n\tdc.b\t(in{picture}Die+{k})\n' for k in range(falls - 1)) + f'\tdc.b\t120\n{last}'
        assert a.count('\tdc.b\t120\n') == 1, name
        t = t[:i] + a.replace('\tdc.b\t120\n', '\tdc.b\t60\n') + b + t[j:]
    if W.NOCTURNAL:                                                         # Giftmacher falls in four pictures
        i = t.index('\nmoaREVENANT_DIE\n')
        a, n = re.subn(r'\tdc\.b\t(\d+)\n\tdc\.b\t\(inRevenantDie\+1\)\n', r'\g<0>\tdc.b\t\1\n\tdc.b\t(inExtra+3)\n', t[i:])
        assert n == 2, n
        t = t[:i] + a
    save('objdata3.a', once(t, '\nmosREVENANT_DAMAGE\n', '\nmosDEATHCAM\n\tdc.w\t<_RLMSHalt\n\nmosREVENANT_DAMAGE\n'))


if __name__ == '__main__':
    main()
    victory()
    if not W.SPEAR:
        print('the death cam: Dr. Schabbs and Hitler; the victory of BJ')
