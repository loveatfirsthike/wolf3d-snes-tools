"""One cartridge with two pictures: Normal (108 columns, drawn twice as wide) and Sharp (216), chosen in the menus.

The engine's Super FX program fills nearly one 32 KB bank of its own. This links the cartridge twice from the same tree,
once with the normal program and once with the sharp one (wolf_hires.py), and puts the sharp program into the last
bank. The 65816 side only picks the bank when the program starts on a new picture (rlirq.a, _SharpOn). Everything
outside refers to the program by its addresses (the enemies' state tables, for one), so both programs keep every routine
at the same address: each routine that differs is filled up with nops to the longer one's length (in steps of 16: the
engine lines up its cached loops, so an odd step would move everything behind it).
"""
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), 'amirun')]
BANK = 0x3F                                                     # the last 32 KB of the 2 MB
MODULES = ('rlautomap', 'rlbuild', 'rldrawf', 'rldrawo', 'rldraww', 'rlsegs3', 'rlsegs4', 'rltracef', 'rltraceo', 'rltraceo3',
           'rltracew2', 'rltracew3', 'rltracew5', 'rlvobjs', 'rlvsegs', 'rlweapons3')
ONCE = ('rle.i', 'rlram7.a', 'sightray.a', 'rl.a', 'rl2.a')
START = 0x16B                                                   # BANK00End - $8000


def engine():
    """The saved setting (menus: wolfscr.a, wolf_pause.py), and the place that obeys it"""
    from wolf_engine import once, save, src
    from wolf_play import now
    save('rlram1.a', once(now('rlram1.a'), '\n;\n;\t>>>   RESET COUNTER', '\n_SharpOn\t\tds.w\t1\t\t; 216 Columns (-1 = on)\n;\n;\t>>>   RESET COUNTER'))
    src('vars.a')
    save('vars.a', once(now('vars.a'), '\tsta\t_MusicOn\n', '\tsta\t_MusicOn\n\tstz\t_SharpOn\n'))
    save('rlirq.a', once(now('rlirq.a'), ";\tmode\t'a!'\n;\tlda\t>GSUPhasePCB,x\t\t\t; Get Starting PCB\n;\tsta\tsfxPCB\n;\tmode\t'A!'\n",
                         f"""	txa					; First Phase = a new Picture
	bne	_RIGSharp
	stz	sfxSFR				; Clear Cache
	lda	_SharpOn			; Normal or Sharp Program?
	and	#${BANK:04x}
	mode	'a!'
	sta	sfxPCB
	mode	'A!'
_RIGSharp
"""))


def link(m):
    """m: amiga.Amiga of the finished tree. Leaves the ROM where Amiga.link() does."""
    fx = m.fx
    source = f'{fx}/HD/source/'
    read = lambda n, where=source: open(where + n, 'rb').read().decode('latin-1').replace('\r\n', '\n')  # noqa: E731

    def write(n, t):
        open(source + n, 'wb').write(t.encode('latin-1'))

    def once(t, a, b):
        assert t.count(a) == 1, (t.count(a), a)
        return t.replace(a, b)

    before = {n: read(n) for n in [x + '.a' for x in MODULES] + list(ONCE)}
    copy = os.path.join('build', 'sharp')
    os.makedirs(copy + '/HD/source', exist_ok=True)
    for n, t in before.items():
        open(f'{copy}/HD/source/{n}', 'wb').write(t.encode('latin-1'))
    subprocess.run([sys.executable, os.path.join(HERE, 'wolf_hires.py'), copy], check=True, stdout=subprocess.DEVNULL)
    sharp = {n: read(n, copy + '/HD/source/') for n in before}
    for k in (before, sharp):                                   # entry points: 72 takes a byte less than 216
        k['rlbuild.a'] = re.sub(r'\tmove\t(r[34],#\(\(RLViewPixX)', r'\tiwt\t\1', k['rlbuild.a'])
    keep = {n: read(n) for n in before}
    try:
        # shared: room for 216 columns, both angle tables, the bank
        write('rle.i', sharp['rle.i'])
        write('rlram7.a', sharp['rlram7.a'])
        rows = re.search(r'\nScreenXAngleTable\n(?:\tdc\.w\t[^\n]*\n)+', sharp['sightray.a']).group(0)
        write('sightray.a', once(before['sightray.a'], '\nScreenXAngleTable\n',
                                 '\n\tpublic\tScreenXAngleTableS\n' + rows.replace('AngleTable', 'AngleTableS') + 'ScreenXAngleTable\n'))
        old = '\tSECTION\tENGINE_GSUCODE,LOAD=$80000000+(BANK00End-$8000),ORG=BANK00End\n'
        near = '\tSECTION\t{},LOAD=$80000000+(BANK00End-$8000),ORG=BANK00End\n'
        far = f'\tSECTION\t{{}},LOAD=$80000000+${BANK * 0x8000:06x}+(BANK00End-$8000),ORG=${BANK:02x}0000+BANK00End\n'

        def module(n, t, pad, w5):
            if w5 and n == 'rltracew5':
                t = t.replace('ScreenXAngleTable', 'ScreenXAngleTableS')
            fill = ''.join('\tdc.b\t' + ','.join(['1'] * min(16, pad - i)) + '\n' for i in range(0, pad, 16))
            return t + f'\n\textern\t_RLGSUCode\n\tSECTION\tENGINE_GSUCODE\n\talign\t16,0\n{fill}_PadEnd{n}\n' \
                       f'\tLTEXT\t"PADEND {n} $%08lx",(_PadEnd{n}-_RLGSUCode)\n'

        names = m.objects('RL')
        order = [n for n in names if n in MODULES]
        pads, size, built = ({n: 0 for n in order}, {n: 0 for n in order}), 0x77C0, False
        for turn in range(8):
            ends, sizes, roms = [], [], []
            for k, texts in enumerate((before, sharp)):
                for n in order:
                    write(n + '.a', module(n, texts[n + '.a'], pads[k][n], k))
                a, b = (near, far) if k == 0 else (far, near)
                write('rl.a', once(before['rl.a'], old, b.format('OTHERCODE') + f'\tds.b\t{size}\n' + a.format('ENGINE_GSUCODE')))
                m.compile(names if not built else order + ['rl'])
                built = True
                out = m.join(names)
                found = dict(re.findall(r'PADEND (\w+) \$(\w+)', out))
                ends.append([int(found[n], 16) for n in order])
                sizes.append(int(re.search(r'RLG=\$(\w+)', out).group(1), 16))
                roms.append(open(f'{fx}/RLOBJ/RL5934.sfc', 'rb').read())
            if ends[0] == ends[1] and sizes == [size, size]:
                break
            size, shift = max(sizes), 0
            for i, n in enumerate(order):                       # each routine as long as the longer of the two
                d = ends[0][i] + shift - ends[1][i]
                pads[d > 0][n] += abs(d)
                shift -= d
        else:
            raise SystemExit(f'the two programs do not line up: {ends} {sizes} {size}')
        at = BANK * 0x8000 + START
        assert START + size <= 0x7FB0, size
        a, b = bytearray(roms[0]), roms[1]
        skip = [(START, START + size), (at, at + size), (0x7FDC, 0x7FE0)]        # both programs, the checksum
        wrong = [i for i in range(len(a)) if a[i] != b[i] and not any(x <= i < y for x, y in skip)]
        assert not wrong, ('differs outside the program', len(wrong), [hex(i) for i in wrong[:10]])
        assert not any(a[at:at + size]) and not any(b[START:START + size])
        a[at:at + size] = b[at:at + size]
        total = (sum(a) - sum(a[0x7FDC:0x7FE0]) + 0x1FE) & 0xFFFF
        a[0x7FDC:0x7FE0] = bytes([~total & 255, ~total >> 8 & 255, total & 255, total >> 8])
        for f in (f'{fx}/RLOBJ/RL5934.sfc', f'{fx}/HD/compbi/RL5934.sfc'):
            open(f, 'wb').write(a)
        return (f'Two pictures on one cartridge: {size} bytes each, filled up by {sum(pads[0].values())} (normal) and '
              f'{sum(pads[1].values())} (sharp), {turn + 1} rounds')
    finally:
        for n, t in keep.items():
            write(n, t)


if __name__ == '__main__':
    if sys.argv[1:] == ['engine']:
        engine()
    else:
        import amiga
        print(link(amiga.Amiga(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)))
