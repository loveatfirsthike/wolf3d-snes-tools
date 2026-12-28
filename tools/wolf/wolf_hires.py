"""Full horizontal resolution (216 instead of 108 columns), as a separate test build.

  py tools/wolf/wolf_hires.py <copy of the finished doom2-fx tree>

The engine works out where walls and objects start and end in full pixels, then halves that and draws every column two
pixels wide. This patch takes the halving out, stage by stage, and draws one pixel per column. It changes the given copy
only; run tools/amirun/amiga.py link --fx <copy> afterwards.
"""
import math
import os
import re
import sys

FX = sys.argv[1]
SOURCE = os.path.join(FX, 'HD/source')


def load(name):
    return open(os.path.join(SOURCE, name), 'rb').read().decode('latin-1').replace('\r\n', '\n')


def save(name, t):
    open(os.path.join(SOURCE, name), 'wb').write(t.encode('latin-1'))


def swap(name, *pairs):
    t = load(name)
    for old, new, *n in pairs:
        n = n[0] if n else 1
        assert t.count(old) == n, (name, t.count(old), old)
        t = t.replace(old, new)
    save(name, t)


def blocks(name, *pairs):
    """Replace inside the `ife useHIGHDETAIL` blocks only."""
    t, seen = load(name), [0] * len(pairs)

    def one(m):
        b = m.group(0)
        for i, (old, new) in enumerate(pairs):
            seen[i] += b.count(old)
            b = b.replace(old, new)
        return b
    t = re.sub(r'^[ \t]*ife\tuseHIGHDETAIL\n.*?^[ \t]*endif', one, t, flags=re.M | re.S)
    assert all(seen), (name, seen)
    save(name, t)


# ---- how much there is of everything
blocks('rle.i', ('(RLViewPixX/2/(2+1))', '(RLViewPixX/(2+1))'), ('((RLViewPixX/3/2)+1)', '((RLViewPixX/3)+1)'))
blocks('rlram7.a', ('(RLViewPixX/3/2)', '(RLViewPixX/3)'))
blocks('rlbuild.a', (')/2\t', ')\t'))
blocks('rltracef.a', ('((RLViewPixX/3/2)+1)', '((RLViewPixX/3)+1)'))
for name in ('rltracew2.a', 'rltracew3.a'):
    blocks(name, ('(RLViewPixX/3/2)', '(RLViewPixX/3)'))
blocks('rlautomap.a', ('\tadd\tr0\n', ''))
blocks('rltraceo3.a', ('\tadd\tr0\n', ''))
blocks('rlsegs4.a', ('(RLViewPixX/2)', '(RLViewPixX)'))

# ---- segments: start and end stay in full pixels
swap('rlsegs3.a', ('\tinc\tr4\n\twith\tr4\n\tasr\n', ''), ('\twith\trXs2\t\t\t\t; Ensure Xs2 ENDS on EVEN Pixel\n\tlsr\n', ''))
t = load('rlsegs4.a')
i = t.index('\tmove\tr0,rXs0\t\t\t\t; Get Xs1\n')
j = t.index('\tmove\t(<SLXsRatioI),r0', i)
save('rlsegs4.a', t[:i] + """	move	rXs1,rXs0			; Xs1 = Xs0
	move	r0,rXs0				; The Ratio still counts pairs of Pixels
	inc	r0
	to	r1
	asr
	from	rXs2
	lsr
	sub	r1
	inc	r0
	bne	_BSL2900			; At least one Pair
	nop
	inc	r0
_BSL2900
	to	r1				; R1 = Address of Segment's Line
	getb
	inc	r14
	add	r0				; Word Offset
""" + t[j:])

# distance along a wall: one step for every pixel now
t = load('rlvsegs.a')
i = t.index("\tfrom\tr1\t\t\t\t; Remove LOWDETAIL STARTPIXEL ODD Bit!\n")
j = t.index('\twith\trVSeg\n', i)
t = t[:i] + t[j:]
for old, new in (('\twith\trdXs\n\tadd\trdXs\n', ''),
                 ('_BV1L6900\n', '_BV1L6900\n\twith\trYInvStep\t\t\t; Half a Step for every Pixel\n\tasr\n\twith\trYInvStepF\n\tror\n')):
    assert t.count(old) == 1, old
    t = t.replace(old, new)
i = t.index('*       CALCULATE STARTING_Y       *')
m = re.compile(r';\twith\tr0\n\tasr\n\twith\trYInvFTemp\n\tror\n').search(t, i)
assert m and m.start() < t.index('\tifn\t0\n', i)
save('rlvsegs.a', t[:m.start()] + t[m.end():])

# texture column: an angle for every pixel
t = load('sightray.a')
i = t.index('ScreenXAngleTable\n')
rows = re.match(r'ScreenXAngleTable\n(?:\tdc\.w\t[^\n]*\n)+', t[i:])
old = [int(v, 16) for v in re.findall(r'dc\.w\t\$(\w+)', rows.group(0))]
new = [round(math.degrees(math.atan((108 - x) / 108)) / 360 * 65536) & 0xFFFF for x in range(216)]
assert len(old) >= 108 and all(abs(a - b) <= 2 or abs(a - b) >= 65534 for a, b in zip(old, new[::2])), list(zip(old, new[::2]))[:5]
save('sightray.a', t[:i] + 'ScreenXAngleTable\n' + ''.join(f'\tdc.w\t${v:04x}\n' for v in new) + t[i + rows.end():])

# ---- objects
swap('rlvobjs.a', ('\tmove\tr1,r4\t\t\t\t; Ensure Xs1 STARTS on EVEN Pixel\n\tinc\tr1\n\twith\tr1\n\tasr\n', '\tmove\tr1,r4\n'),
     ('\twith\trX\t\t\t\t; Ensure Xs2 ENDS on EVEN Pixel\n\tasr\n', ''),
     # the branch eats what follows it as a number: 216 takes two bytes where 108 took one
     ('\tblt\t_BOL5800-1\t\t\t; Yes!  Can\'t Draw It!\n', '\tblt\t_BOL5800-2\n'),
     ('\tmove\tr0,#(RLViewPixX/2)\n', '\tmove\tr0,#(RLViewPixX)\n'))
t = load('rltraceo.a')
i = t.index('GET VISIBLE OBJECT X1/X2')
old = '\tinc\tr0\n;\twith\tr0\n\tasr\n'
assert old in t[i:i + 120]
save('rltraceo.a', t[:i] + t[i:].replace(old, '', 1))
swap('rlweapons3.a', ('#(((RLViewPixX/2)-16)>>1)', '#((RLViewPixX/2)-16)', 2))

# ---- drawing: walls
t = load('rldraww.a')
for old, new, n in (
        ('#((RLViewPixX/3)*0)-2\t', '#((RLViewPixX/3)*0)-1\t', 1), ('#(RLViewPixX/3/2)+1', '#(RLViewPixX/3)+1', 1),
        ("\tinc\tr1\t\t\t\t; Move to next PixelStrip's X Coordinate\n\tdec\trStripCount", '\tdec\trStripCount', 1),
        ('\tplot\t\t\t\t\t; Draw the PixelBlock\n\tplot\n\tdec\tr1\t\t\t\t; Move back to correct X Coordinate\n',
         '\tplot\t\t\t\t\t; Draw the Pixel\n', 2)):
    assert t.count(old) == n, (old, t.count(old))
    t = t.replace(old, new)
save('rldraww.a', t)

# ---- drawing: floors and ceilings (still dithered; now of any width)
t = load('rldrawf.a')
for old, new in (
        ('\tto\tr1\n\tadd\tr0\n', '\tto\tr1\n\tadd\t#0\n'),
        ('\tplot\t\t\t\t\t; Draw the PixelPair\n\tfrom\tr4\n\tcolor\n\tloop\n\tplot\n',
         '\tplot\t\t\t\t\t; Draw the first Pixel\n\tdec\tr12\n\tbeq\t_DFL8000\n\tnop\n\tfrom\tr4\n\tcolor\n\tloop\n\tplot\n'),
        ('\twith\tr4\n\tadd\tr4\n;\twith\tr0\n\tadd\tr4\n', ';\twith\tr0\n\tadd\tr4\n'),
        ('\tplot\t\t\t\t\t; Draw the PixelPair\n\tloop\n\tplot\n', '\tloop\n\tplot\n')):
    assert t.count(old) == 1, (old, t.count(old))
    t = t.replace(old, new)
save('rldrawf.a', t)

# ---- drawing: objects
t = load('rldrawo.a')
for old, new, n in (
        ('\tlob\n\twith\tr1\n\tadd\tr1\n', '\tlob\n', 1),
        ('\tbeq\t_DOL4800\n\tplot\n\tdec\tr1\t\t\t\t; Move back to correct X Coordinate\n\tdec\tr1\n',
         '\tbeq\t_DOL4800\n\tdec\tr1\t\t\t\t; Move back to correct X Coordinate\n', 2)):
    assert t.count(old) == n, (old, t.count(old))
    t = t.replace(old, new)
save('rldrawo.a', t)
print('full horizontal resolution patched into', FX)
