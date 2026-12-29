"""Checks the converted levels in build/WOLF.WAD against the original maps: every tile must lie in the right kind of
sector, seen both by the BSP tree and by the plain outline, and every sector outline must be closed.
Arguments: original floor numbers (default all)."""
import collections
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'heretic')]
from nodecheck import bsp_sector, poly_sector  # noqa: E402
import wolf_data as W  # noqa: E402
import wolf_wad  # noqa: E402

maps, _ = wolf_wad.split_maps(wolf_wad.read(W.WAD))
bad = 0
for k, number in enumerate(W.MAPS):
    if len(sys.argv) > 1 and str(number) not in sys.argv[1:]:
        continue
    m = maps[W.MARKERS[k]]
    _, w, h, walls, objs = W.dos_map(number)
    ox, oy = -32 * w, 32 * h
    sec = [struct.unpack_from('<hh8s8sHHH', m['SECTORS'], i) for i in range(0, len(m['SECTORS']), 26)]
    ln = [struct.unpack_from('<7H', m['LINEDEFS'], i) for i in range(0, len(m['LINEDEFS']), 14)]
    sd = lambda s: struct.unpack_from('<H', m['SIDEDEFS'], 30 * s + 28)[0]
    deg = collections.Counter()
    for v1, v2, fl, sp, tag, s1, s2 in ln:
        f, b = sd(s1), sd(s2) if s2 != 0xFFFF else None
        if f == b:                                                     # a door between two ends of one room
            assert sp in (1, 26, 27, 28), (number, 'line with the same room on both sides')
            continue
        for s in (f, b):
            if s is not None:
                deg[s, v1] += 1
                deg[s, v2] += 1
    open_ = [c for c, n in deg.items() if n % 2]
    errs, used = [], set()
    pos = {(struct.unpack_from('<hh', m['THINGS'], i)) for i in range(0, len(m['THINGS']), 10)}
    room = {}
    for y in range(h):
        for x in range(w):
            t = walls[y * w + x]
            if t < 90 and objs[y * w + x] != 98:
                continue
            X, Y = ox + 64 * x + 32, oy - 64 * y - 32
            for dx, dy in ((0, 0), (17, 9), (-20, -13), (11, -23), (-29, 26)):
                a, b = bsp_sector(m, X + dx, Y + dy), poly_sector(m, X + dx, Y + dy)
                if b is None:
                    break                                              # not reachable from the start: not built
                want = 0 if objs[y * w + x] == 98 else None              # (doors slide: their tiles are open)
                high = sec[a][1] - sec[a][0]
                if a != b or (want == 0) != (high == 0) and not 90 <= t <= 101 or want == 0 and high:
                    errs.append((x, y, t, a, b, high))
    print(f'floor {number}: {"ok" if not errs and not open_ else "WRONG"} {errs[:5]} open outlines {open_[:4]}')
    bad += len(errs) + len(open_)
sys.exit(bool(bad))
