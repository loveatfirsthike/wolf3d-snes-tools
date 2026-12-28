"""Doors that slide sideways, like the original's (run `engine` after wolf_sfx.py and `levels` after RIPDOOM).

A door is one flat line in the middle of its tile, from A (the end it slides into) to B. For drawing it is cut at a
point X into the leaf (a wall, seen from both sides) and the opening. X lies on B while the door is closed and moves
to A; only its rotated position is overridden, so the BSP never changes. For walking, shooting and sight the door is
the whole line A-B: closed until the leaf has gone completely (rllfSolid of the line in RAM).

Level data: door k's point X is vertex k, the face of its front leaf is face 2*k (the texture offset of that side
follows the leaf), k is the line's tag, and lines and segments of doors carry the flag $80.

usage: py tools/wolf/wolf_doors.py engine | levels E1M1 ..."""
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
import wolf_data as W  # noqa: E402
from wolf_engine import FX, SOURCE, once, save, src  # noqa: E402

EXTRA = os.path.join(W.ROOT, 'build', 'doom2', 'extra_e1')
SLIDE = 0x80
SPEED = 9                   # 1/8 units per 60th of a second: 64 units in 0.95 s (original: 64 tics at 70 Hz = 0.91 s)
REACH = 40                  # nobody this close to the middle of a door, or it stays open


def now(name):
    src(name)
    return open(os.path.join(SOURCE, name), 'rb').read().decode('latin-1').replace('\r\n', '\n')


# ---- the engine -----------------------------------------------------------------------------------------------------
STATES = f'''
;
;	* * * * * * *       WOLFENSTEIN: SLIDING DOORS       * * * * * * *
;
;	R3  = Line's LineFlags (also what a task is found by)
;	R14 = Line in ROM
;	R12 = Return Address
;
_RLAddSlideDoor
	move	rSectorData,r3
	link	#3
	iwt	r15,#<_RLFindPlatformTask
	moves	rTaskData,rTaskData
	beq	_RASD500			; Closed: open it
	nop
	ldw	(rTaskData)
	move	r1,#(_TPCSlide-_TPlatformCode)
	sub	r1				; Open,Opening,Hold,Holding,Close,Closing,Gone
	beq	_RASD800
	nop
	sub	#8
	beq	_RASD800
	nop
	blt	_RASD300
	nop
	sub	#2
	bne	_RASD800
	nop
	bra	_RASD380			; Closing -> Open
	from	r1
_RASD300
	from	r1				; Opening/Hold/Holding -> Close
	add	#8
_RASD380
	stw	(rTaskData)
_RASD800
	jmp	r12
	nop

_RASD500
	move	r6,r14
	link	#4
	iwt	r15,#<_RLAddPlatformTask
	nop
	move	r0,#(_TPCSlide-_TPlatformCode)
	stw	(rTaskData)
	from	rTaskData
	to	r1
	add	#rlpdtDoor
	from	r6
	stw	(r1)
	inc	r1
	inc	r1
	from	rSectorData
	stw	(r1)
	inc	r1
	inc	r1
	sub	r0				; Not open at all yet
	stw	(r1)
	move	r9,#<(_TPlatform-1)
	move	r11,r12
	iwt	r15,#<_RLAddTask
	nop

;	>>>   A GUARD WANTS THROUGH: R0 = 0 = IS OPEN, ELSE WAIT   <<<
_RLEnemyAddSlideDoor
	move	rSectorData,r3
	link	#3
	iwt	r15,#<_RLFindPlatformTask
	moves	rTaskData,rTaskData
	beq	_RASD500
	nop
	ldw	(rTaskData)
	move	r1,#(_TPCSlide-_TPlatformCode)
	sub	r1
	lsr
	sub	#2				; Hold
	beq	_REASD900
	nop
	dec	r0				; Holding
	beq	_REASD900
	nop
	bmi	_REASD800			; Open/Opening
	nop
	sub	#3
	beq	_REASD800			; Gone
	nop
	from	r1				; Close/Closing -> Open
	stw	(rTaskData)
_REASD800
	ibt	r0,#1
_REASD900
	jmp	r12
	nop

;	>>>   R0 = STEP, R1 = POINTER TO HOW FAR THE DOOR IS OPEN (1/8 UNITS)   <<<
_TSlideStep
	from	rTaskData
	to	r1
	add	#8
	from	rFPSCount
	umult	#{SPEED}
	jmp	r11
	nop

;	>>>   R4 = SOUND ORIGIN   <<<
_TSlideOrigin
	move	r0,#<(EMBSP+2)			; Lines and Vertexes have a Bank of their own
	ldb	(r0)
	romb
	from	rTaskData
	add	#rlpdtDoor
	to	r14
	ldw	(r0)
	getb
	inc	r14
	getbh
	move	r4,(<EMVERTEXES)
	with	r4
	add	r0
	jmp	r11
	nop

_TSlideOpen
	link	#4
	iwt	r15,#<_TSlideOrigin
	nop
	move	r3,#<(sxDoorOpen-1)
	iwt	r15,#<_TPlatformSound
	nop

_TSlideOpening
	link	#4
	iwt	r15,#<_TSlideStep
	nop
	to	r2
	ldw	(r1)
	add	r2
	iwt	r2,#(64*8)
	cmp	r2
	blt	_TSO500
	nop
	from	r2
	stw	(r1)
	from	rTaskData			; Now everything gets through
	add	#rlpdtSectorData
	to	r1
	ldw	(r0)
	ldb	(r1)
	bic	#rllfSolid
	stb	(r1)
	iwt	r15,#<_TPlatform2
	nop
_TSO500
	stw	(r1)
	iwt	r15,#<_TPlatform3
	nop

_TSlideClose
	move	r0,#<(EMBSP+2)
	ldb	(r0)
	romb
	from	rTaskData			; Middle of the door: R5, R6
	add	#rlpdtDoor
	to	r14
	ldw	(r0)
	to	r2
	getb
	inc	r14
	with	r2
	getbh
	inc	r14
	to	r3
	getb
	inc	r14
	with	r3
	getbh
	move	r4,(<EMVERTEXES)
	from	r2
	to	r14
	add	r4
	to	r5
	getb
	inc	r14
	with	r5
	getbh
	inc	r14
	to	r6
	getb
	inc	r14
	with	r6
	getbh
	from	r3
	to	r14
	add	r4
	getb
	inc	r14
	getbh
	inc	r14
	add	r5
	to	r5
	asr
	getb
	inc	r14
	getbh
	add	r6
	to	r6
	asr
	iwt	r1,#<_RLMObjects		; Somebody in the way?
	iwt	r3,#{REACH}
	iwt	r2,#MaxRLMObjects
_TSCL200
	from	r1
	add	#rloFlags
	ldw	(r0)
	and	#rlpfSolid
	beq	_TSCL400
	nop
	from	r1
	add	#rloX
	ldw	(r0)
	sub	r5
	bpl	_TSCL300
	nop
	not
	inc	r0
_TSCL300
	cmp	r3
	bge	_TSCL400
	nop
	from	r1
	add	#rloY
	ldw	(r0)
	sub	r6
	bpl	_TSCL350
	nop
	not
	inc	r0
_TSCL350
	cmp	r3
	bge	_TSCL400
	nop
	iwt	r15,#<_TPlatform3		; Yes: try again later
	nop
_TSCL400
	iwt	r0,#rloSize
	with	r1
	add	r0
	dec	r2
	bne	_TSCL200
	nop
	from	rTaskData			; Nobody: nothing gets through any more
	add	#rlpdtSectorData
	to	r1
	ldw	(r0)
	ldb	(r1)
	or	#rllfSolid
	stb	(r1)
	link	#4
	iwt	r15,#<_TSlideOrigin
	nop
	move	r3,#<(sxDoorClose-1)
	iwt	r15,#<_TPlatformSound
	nop

_TSlideClosing
	link	#4
	iwt	r15,#<_TSlideStep
	nop
	to	r2
	ldw	(r1)
	from	r2
	sub	r0
	bmi	_TSC500
	nop
	beq	_TSC500
	nop
	stw	(r1)
	iwt	r15,#<_TPlatform3
	nop
_TSC500
	sub	r0
	stw	(r1)
	iwt	r15,#<_TPlatform2
	nop
'''

VERTEX = '''
;
;	* * * * * * *       WOLFENSTEIN: MOVING EDGES OF THE SLIDING DOORS       * * * * * * *
;
_BS2LSlide
	iwt	r10,#<_RLPlatTasks
	iwt	r12,#MaxRLMPlats
	bra	_BS2S200
	nop
_BS2S800
	with	r10
	add	#rlptSize+2
	dec	r12
	bne	_BS2S200
	nop
	iwt	r15,#<_BS2LSlide9
	nop
_BS2S200
	ldw	(r10)				; A sliding door?
	move	r1,#(_TPCSlide-_TPlatformCode)
	sub	r1
	bmi	_BS2S800
	nop
	from	r10				; How far open?
	add	#8
	ldw	(r0)
	lsr
	lsr
	to	r11
	lsr
	beq	_BS2S800
	nop
	from	r10
	add	#4
	to	r14				; Line
	ldw	(r0)
	to	r7
	getb
	inc	r14
	with	r7
	getbh
	inc	r14
	to	r8
	getb
	inc	r14
	with	r8
	getbh
	inc	r14
	with	r14
	add	#(rllTag-rllFlags)
	getb					; R9 = Rotated Vertex
	add	r0
	add	r0
	iwt	r1,#<_RLVertexes
	to	r9
	add	r1
	from	r7				; Vertex 1: R7, R1
	to	r14
	add	rVBase
	to	r7
	getb
	inc	r14
	with	r7
	getbh
	inc	r14
	to	r1
	getb
	inc	r14
	with	r1
	getbh
	from	r8				; Vertex 2: R8, R13
	to	r14
	add	rVBase
	to	r8
	getb
	inc	r14
	with	r8
	getbh
	inc	r14
	to	r13
	getb
	inc	r14
	with	r13
	getbh
	move	r6,r11				; Vertex 2 + (Vertex 1 - Vertex 2) * Open / 64
	from	r7
	sub	r8
	mult	r6
	asr
	asr
	asr
	asr
	asr
	asr
	to	r7
	add	r8
	from	r1
	sub	r13
	mult	r6
	asr
	asr
	asr
	asr
	asr
	asr
	to	r1
	add	r13
	move	r0,(<ViewX)			; Rotate it (see below)
	with	r7
	sub	r0
	with	r1
	sub	rViewY
	move	r6,(<RLSin)
	from	r7
	fmult
	to	r8
	rol
	from	r1
	fmult
	to	r11
	rol
	move	r6,rCos
	from	r1
	fmult
	rol
	add	r8
	sub	#RLScreenPlane
	stw	(r9)
	inc	r9
	inc	r9
	from	r7
	fmult
	rol
	sub	r11
	stw	(r9)
	iwt	r15,#<_BS2S800
	nop
'''

OFFSET = '''
;
;	* * * * * * *       WOLFENSTEIN: THE PICTURE MOVES WITH A SLIDING DOOR       * * * * * * *
;
_BV1LSlide
	move	r0,#<(EMBSP+2)
	ldb	(r0)
	romb
	iwt	r10,#<_RLPlatTasks
	iwt	r12,#MaxRLMPlats
_BV1S200
	ldw	(r10)
	move	r1,#(_TPCSlide-_TPlatformCode)
	sub	r1
	bmi	_BV1S800
	nop
	from	r10
	add	#8
	ldw	(r0)
	lsr
	lsr
	to	r9
	lsr
	beq	_BV1S800
	nop
	from	r10
	add	#4
	to	r14
	ldw	(r0)
	with	r14
	add	#rllTag
	getb
	add	r0
	move	r1,(<EMFACES)
	to	r11				; Face of the front leaf
	add	r1
	iwt	r7,#<(_RLVSegList+rlvFace)
	move	r8,(<VSegListEnd)
	move	r0,#rlvFace
	with	r8
	add	r0
	move	r6,#rlvSize
_BV1S400
	from	r7
	cmp	r8
	beq	_BV1S800
	nop
	ldw	(r7)
	cmp	r11
	bne	_BV1S600
	nop
	with	r7
	add	#(rlvFaceOffsetX-rlvFace)
	from	r9
	stb	(r7)
	bra	_BV1S800
	nop
_BV1S600
	with	r7
	bra	_BV1S400
	add	r6
_BV1S800
	with	r10
	add	#rlptSize+2
	dec	r12
	bne	_BV1S200
	nop
	iwt	r15,#<_BV1LSlide9
	nop
'''


def tail(t, code):
    """Add code at the end of a source (some end with END)"""
    i = t.upper().rfind('\n\tEND\n')
    return t[:i] + code + t[i:] if i > 0 and not t[i + 5:].strip() else t.rstrip() + '\n' + code


def engine():
    t = now('rle.i')
    if 'rllfSlide' not in t:
        t = once(t, 'rllfDontDraw		equ	$0020', 'rllfSlide		equ	$0080			;  LINE is a SLIDING DOOR (Wolfenstein)\n'
                 'rllfDontDraw		equ	$0020')
        save('rle.i', t)

    t = now('rldoors.a')                    # as wolf_sfx.py leaves it
    save('rlobjects.i', re.sub(r'\nodrUseXY\t\tequ\t\S+', '\nodrUseXY\t\tequ\t94', now('rlobjects.i')))   # doors open from anywhere in the next tile
    save('rldoors.a', t.split(STATES[:60])[0].rstrip() + '\n' + STATES)
    t = src('rlplats.a')
    k = '_TPCKillMovingFloor\n\tdc.w\t<_TPlatformKill\t\t\t; Remove Lift\n'
    assert t.count(k) == 1
    save('rlplats.a', t.replace(k, k + ''';	>>>   WOLFENSTEIN: SLIDING DOOR (MUST BE THE LAST ONES)   <<<
_TPCSlide
	dc.w	<_TSlideOpen
	dc.w	<_TSlideOpening
	dc.w	<_TDoorHold4Sec
	dc.w	<_TDoorHold
	dc.w	<_TSlideClose
	dc.w	<_TSlideClosing
	dc.w	<_TPlatformKill
'''))

    # drawing
    t = src('rlsegs2.a')
    t = once(t, '\tmove\t(<RLCos),rCos\t\t\t; COSINE CONSTANT\n', '''	move	(<RLCos),rCos			; COSINE CONSTANT
	iwt	r15,#<_BS2LSlide		; Wolfenstein: sliding doors
	nop
_BS2LSlide9
''')
    save('rlsegs2.a', tail(t, VERTEX))
    t = src('rlsegs3.a')
    i = t.index('PLAYER IS TO THE RIGHT OF THE SEGMENT')
    old = '\tbpl\t_BS3L4000\t\t\t; >= 0 = LEFT\n'
    assert t[i:].count(old) == 1
    save('rlsegs3.a', t[:i] + t[i:].replace(old, '''	bmi	_BS3L3900
	from	r1				; Seen edge-on (or a door's empty half)?
	or	r2
	bne	_BS3L4000			; > 0 = LEFT
	nop
_BS3L3900
	nop
'''))
    t = src('rlvsegs.a')
    save('rlvsegs.a', tail(once(t, '\n_BV1L9000\n', '\n_BV1L9000\n\tiwt\tr15,#<_BV1LSlide\n\tnop\n_BV1LSlide9\n'), OFFSET))

    # a closed door stops everybody
    t = src('rllines.a')
    save('rllines.a', once(t, '\tbit\t#rllfSolid\t\t\t; Is Line SOLID?\n', '''	bit	#rllfSlide			; Sliding doors start closed
	beq	_RILD205
	ora	#rllfSolid
	bra	_RILD240
_RILD205
	bit	#rllfSolid			; Is Line SOLID?
'''))
    t = src('rlmove2.a')
    t = once(t, '\n_RM2XY8400\n', '''
_RM2XY8400
	nop					; (a jump here brings half a MOVE along)
	from	rMoveLinesPtr			; A sliding door?
	to	r2
	sub	#(rlmlHighFloorHeight-rlmlFlags)
	to	r1
	ldb	(r2)
	with	r1
	lob
	bmi	_RM2XYSlide
	nop
_RM2XY8500
''')
    save('rlmove2.a', once(t, '\n\tCACHEE\t_RLMoveXY2\n', '''
_RM2XYSlide
	with	r2
	sub	#(rlmlFlags-rlmlLine)
	to	r1
	ldw	(r2)
	iwt	r2,#<_RLLineFlags
	with	r2
	add	r1
	to	r1
	ldb	(r2)
	with	r1
	lsr
	bcc	_RM2XYSlide8			; Open
	nop
	move	rLowCeiling,r0			; Closed: no room to pass
_RM2XYSlide8
	iwt	r15,#<_RM2XY8500
	nop

	CACHEE	_RLMoveXY2
'''))
    t = src('rlenemies2.a')
    t = once(t, '''	getb
;
;	with	r0				; TRANSPARENT?
	lsr
	with	r4				; Get Divisor (L2-L1)
''' if t.count('\tgetb\n;\n;\twith\tr0\t\t\t\t; TRANSPARENT?\n') else '''	getb
;	with	r0				; TRANSPARENT?
	lsr
	with	r4				; Get Divisor (L2-L1)
''', '''	getb
	lob					; A sliding door?
	bmi	_RLE2T4500
;	with	r0				; TRANSPARENT?
	lsr
	with	r4				; Get Divisor (L2-L1)
''')
    t = once(t, '\n_RLE2T4900\n', '''
_RLE2T4500
	iwt	r15,#<_RLE2TSlide
	nop
_RLE2T4900
''')
    t = once(t, '\n\tCACHEE\t_RLEnemiesTarget2\n', '''
	CACHEE	_RLEnemiesTarget2

_RLE2TSlide
	from	rSegPtr				; Sliding door: closed?
	to	r14
	sub	#1
	getb
	inc	r14
	getbh
	iwt	r1,#<_RLLineFlags
	add	r1
	ldb	(r0)
	lsr
	bcs	_RLE2TSlide8
	nop
	iwt	r15,#<_RLE2T4900
	nop
_RLE2TSlide8
	iwt	r15,#<_RLE2T2000+1
	alt1
''')
    save('rlenemies2.a', t)
    t = src('rlradius.a')
    i = t.index('OBJECT->TARGET RAY INTERSECTS SEGMENT!')
    j = t.index('\tgetb\n', i)
    k = t.index('\tmove\tr0,(<ENRadiusLine)\t\t; Get Line*2\n', j)
    save('rlradius.a', t[:j] + '\tgetb\n\tlob\t\t\t\t\t; A sliding door?\n\tbmi\t_RLRD4200\n' + t[j + 6:k] + '_RLRD4200\n' + t[k:])

    # opening
    t = src('rluse2.a')
    k = '\n_UDoorOpenClose\n'
    t = once(t, k, k + '''	move	r0,#<(EMBSP+2)
	ldb	(r0)
	romb
	move	r14,(<ULLine)
	with	r14
	sub	#rllType
	move	r12,(<ULReturnAddress)
	iwt	r15,#<_RLAddSlideDoor
	nop
''')
    t = once(t, '\n_RU2XY4800\n', '''
_RU2XY4800
	dec	rUseLinesPtr			; Sliding doors open from both sides
	dec	rUseLinesPtr
	to	r2
	ldw	(rUseLinesPtr)
	inc	rUseLinesPtr
	inc	rUseLinesPtr
	move	r6,#rllSize
	from	r2
	lmult
	move	r1,(<EMLINES)
	with	r1
	add	#rllFlags
	from	r4
	to	r14
	add	r1
	getb
	lob
	bmi	_RU2XY5000
	nop
''')
    save('rluse2.a', t)
    t = src('rlenemies4.a')
    i = t.index(';	>>>   GET LINE FACE   <<<', t.index('\n_RLEM6000\n'))
    j = t.index('\n_RLEM6500\n', i)
    save('rlenemies4.a', t[:i] + ''';	>>>   WOLFENSTEIN: A SLIDING DOOR   <<<
;
	with	r14
	sub	#rllType
	ldw	(r2)				; Line#
	iwt	r3,#<_RLLineFlags
	with	r3
	add	r0
	move	r12,#<_RLEM6500
	iwt	r15,#<_RLEnemyAddSlideDoor
	nop
''' + t[j:])


# ---- the levels -----------------------------------------------------------------------------------------------------
def slide(where, doors):
    """doors: (line, type) of one level"""
    read = lambda n: open(os.path.join(where, n), 'rb').read()             # noqa: E731
    mark = os.path.join(where, 'SEGS.slide')
    if os.path.exists(mark) and open(mark, 'rb').read() == read('SEGS'):
        return None
    lines = [list(r) for r in struct.iter_unpack('<HHHHHBB', read('LINES'))]
    segs = list(struct.iter_unpack('<HHBBBHH', read('SEGS')))
    areas = list(struct.iter_unpack('<BHB', read('AREAS')))
    verts, faces = read('VERTEXES'), read('FACES')
    n = len(doors)
    base = min(p for r in lines + segs for p in r[:2])
    assert max(p for r in lines + segs for p in r[:2]) == base + len(verts) - 4 and n < 256, where
    at = lambda p: verts[p - base:p - base + 4]                             # noqa: E731
    first, back, cut = b'', b'', {}
    head = b''.join(at(lines[l][1]) for l, _ in doors)
    for k, (l, kind) in enumerate(doors):
        a, b, flags = lines[l][:3]
        mine = {s[:2]: i for i, s in enumerate(segs) if s[6] == l}
        assert set(mine) == {(a, b), (b, a)}, (where, l, 'the door line is cut')
        f, g = (segs[mine[q]] for q in ((a, b), (b, a)))
        x = base + 4 * k
        first += bytes((faces[f[5]], faces[f[5] + 2]))
        cut[mine[a, b]] = [(a + 4 * n, x, 1 | SLIDE, 0, 0, 2 * k, l), (x, b + 4 * n, f[2] & ~5 | SLIDE, 0, 0, f[5] + 2 * n, l)]
        cut[mine[b, a]] = [(b + 4 * n, x, g[2] & ~5 | SLIDE, 0, 0, g[5] + 2 * n, l),
                           (x, a + 4 * n, 1 | SLIDE, 0, 0, 2 * n + len(faces) + len(back), l)]
        back += bytes((faces[g[5]], faces[g[5] + 2]))
        lines[l][2] = flags & ~1 | 0x10 | SLIDE | 0x800 | (0x2000 if kind == 1 else 0)
        lines[l][5:] = [kind, k]
    out, begin = [], []
    for i, s in enumerate(segs):
        begin.append(len(out))
        out += cut.get(i) or [(s[0] + 4 * n, s[1] + 4 * n, *s[2:5], s[5] + 2 * n, s[6])]
    begin.append(len(out))
    areas = [(begin[f // 11 + c] - begin[f // 11], 11 * begin[f // 11], s) for c, f, s in areas]
    new = dict(SEGS=b''.join(struct.pack('<HHBBBHH', *s) for s in out), AREAS=b''.join(struct.pack('<BHB', *a) for a in areas),
               LINES=b''.join(struct.pack('<HHHHHBB', r[0] + 4 * n, r[1] + 4 * n, *r[2:4], r[4] + 2 * n, *r[5:]) for r in lines),
               VERTEXES=head + verts, FACES=first + faces + back)
    for name, d in new.items():
        open(os.path.join(where, name), 'wb').write(d)
    open(mark, 'wb').write(new['SEGS'])
    return n


def levels(slots):
    for s in slots:
        doors = list(struct.iter_unpack('<HB', open(os.path.join(EXTRA, s + '.sld'), 'rb').read()))
        n = slide(os.path.join(FX, 'HD2', 'REALITY2', 'LEVELS', s), doors)
        print(s, 'done before' if n is None else f'{n} sliding doors')


if __name__ == '__main__':
    if sys.argv[1] == 'engine':
        engine()
    else:
        levels(sys.argv[2:])
