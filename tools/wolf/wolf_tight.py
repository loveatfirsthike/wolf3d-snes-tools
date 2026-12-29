"""Makes room on a full cartridge without losing anything. Run last, before the link. Arguments: level slots.

BLOCKMAP: each square of the map has a list of the walls that cross it, in any order. A list that is part of another one
can be its end, if the walls that both have in common come last there.
CUT: Doom's chainsaw, rocket launcher, plasma gun and BFG can't be had in Wolfenstein: their pictures stay out.
SCR: the screens' run-length files (type 4) are packed again, tighter (see doom2_tight.py)."""
import glob
import os
import re
import struct
import sys

import numpy as np
from scipy.optimize import linear_sum_assignment

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'heretic'), os.path.join(HERE, '..', 'doom2')]
import rlpack  # noqa: E402
import snes_music as sm  # noqa: E402
from wolf_engine import FX, save, src  # noqa: E402

NO_GUNS = 'ChainSaw|Rocket|Plasma|BFG'
END, HEAD, RL = 0xFFFF, 6, 4


def lists(b):
    """The engine's blockmap (origin x, y, columns, rows, then for each square the way from there to its list, plus 1)"""
    out = []
    for i in range(b[4] * b[5]):
        at, s = HEAD + 2 * i, []
        k = at + 1 + struct.unpack_from('<H', b, at)[0]
        while struct.unpack_from('<H', b, k)[0] != END:
            s.append(struct.unpack_from('<H', b, k)[0])
            k += 2
        out.append(frozenset(s))
    return out


def blockmap(b):
    want = lists(b)
    sets = sorted(set(want), key=lambda s: (len(s), sorted(s)))
    gain = np.array([[len(a) + 1 if a < c else 0 for c in sets] for a in sets])
    inside = {i: j for i, j in zip(*linear_sum_assignment(-gain)) if gain[i, j]}       # list i is the end of list j
    ends = {j: i for i, j in inside.items()}
    at, data, base = {}, [], HEAD + 2 * len(want)
    for top in (i for i in range(len(sets)) if i not in inside):
        chain = [top]
        while chain[-1] in ends:
            chain.append(ends[chain[-1]])
        for i, smaller in zip(chain, chain[1:] + [None]):
            at[sets[i]] = base + 2 * len(data)
            data += sorted(sets[i] - (sets[smaller] if smaller is not None else frozenset()))
        data.append(END)
    out = b[:HEAD] + b''.join(struct.pack('<H', at[s] - HEAD - 2 * i - 1) for i, s in enumerate(want)) + struct.pack(f'<{len(data)}H', *data)
    assert lists(out) == want
    return out


def guns():
    for name, files in (('rlcutdef.a', 1), ('rlcutdata.a', 3)):
        t, n = re.subn(rf'\timage\tRLDATA:CUT/(?:{NO_GUNS})/\.\w+\n', '\tdc.w\t0\n', src(name))
        assert n == 4 * files, (name, n)
        save(name, t)


def main():
    guns()
    old = new = 0
    for s in sys.argv[1:]:
        p = os.path.join(FX, 'HD2', 'REALITY2', 'LEVELS', s, 'BLOCKMAP')
        b = open(p, 'rb').read()
        t = blockmap(b)
        old, new = old + len(b), new + min(len(t), len(b))
        if len(t) < len(b):
            open(p, 'wb').write(t)
    print(f'blockmaps: {new} bytes, {old - new} saved')
    raws = {}
    for p in sorted(glob.glob(os.path.join(FX, 'HD2/REALITY2/DATA/SCR/*.C'))):
        b = open(p, 'rb').read()
        kind, size, packed = struct.unpack_from('<HHH', b)
        if kind == RL and packed == len(b) - 4:
            raws[p] = sm.unpack_rl(b[4:], size)
    best, saved = rlpack.pack_all(raws.values()), 0
    for p, raw in raws.items():
        t = struct.pack('<HHH', RL, len(raw), len(best[raw]) + 2) + best[raw]
        assert sm.unpack_rl(t[4:], len(raw)) == raw, p
        if len(t) < os.path.getsize(p):
            saved += os.path.getsize(p) - len(t)
            open(p, 'wb').write(t)
    print(f'screens packed tighter: {len(raws)} checked, {saved} bytes saved')


if __name__ == '__main__':
    main()
