"""Builds build/WOLF.WAD from the player's own files: Doom II (palette, sounds), the WolfenDoom conversion (pictures)
and the original Wolfenstein 3D (level layouts, a few pictures). doom2_art / doom2_levels / RIPDOOM read it.

Level shape: every tile is 64 units. Rooms joined without a door are one sector; a door is one line in the
middle of its tile, which wolf_doors.py turns into a leaf that slides sideways; a secret wall is a closed tile that opens upward once, when used.
"""
import collections
import json
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'heretic')]
import heretic_art as H  # noqa: E402
import nodebuild  # noqa: E402
from nodecheck import bsp_sector  # noqa: E402
import wolf_data as W  # noqa: E402

LUMPS = ('THINGS', 'LINEDEFS', 'SIDEDEFS', 'VERTEXES', 'SEGS', 'SSECTORS', 'NODES', 'SECTORS', 'REJECT', 'BLOCKMAP')
HIGH, MAX_LINE = 64, 4096
SHADOWS = (52, 53, 55)
DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))


def read(path):
    d = open(path, 'rb').read()
    n, off = struct.unpack_from('<II', d, 4)
    out = []
    for i in range(n):
        o, s, name = struct.unpack_from('<II8s', d, off + 16 * i)
        out.append((name.split(b'\0')[0].decode('latin-1').upper(), d[o:o + s]))
    return out


def split_maps(lumps):
    maps, rest, i = {}, [], 0
    while i < len(lumps):
        if i + 1 < len(lumps) and lumps[i + 1][0] == 'THINGS':
            maps[lumps[i][0]] = dict(lumps[i + 1:i + 11])
            i += 11
        else:
            rest.append(lumps[i])
            i += 1
    return maps, rest


def patch(px, w, h, left=0, top=0):
    """{(x, y): colour} -> a Doom picture lump"""
    cols = []
    for x in range(w):
        c, y = bytearray(), 0
        while y < h:
            if (x, y) not in px:
                y += 1
                continue
            e = y
            while e < h and (x, e) in px and e - y < 128:
                e += 1
            run = bytes(px[x, k] for k in range(y, e))
            c += bytes([y, len(run), run[0]]) + run + run[-1:]
            y = e
        cols.append(bytes(c) + b'\xff')
    at, off = 8 + 4 * w, []
    for c in cols:
        off.append(at)
        at += len(c)
    return struct.pack('<hhhh', w, h, left, top) + struct.pack(f'<{w}I', *off) + b''.join(cols)


# ---- pictures ---------------------------------------------------------------------------------------------------
def pictures(base, tc):
    """-> (texture lumps, sprite lumps)"""
    both = H.Wad.__new__(H.Wad)
    both.lumps = base + tc
    both.by = dict(base)
    both.by.update({n: d for n, d in tc if d})
    texs = H.textures(both)
    doom = [tuple(both.by['PLAYPAL'][3 * i:3 * i + 3]) for i in range(256)]
    near = [min(range(256), key=lambda k: H.rgb_dist(c, doom[k])) for c in W.palette()]
    vs = W.VSwap()

    def texture(name):
        rows = H.compose(both, texs[name])[:64]                 # most are the same 64 high picture twice
        return {(x, y): max(c, 0) for y, r in enumerate(rows) for x, c in enumerate(r)}
    tex = {}
    for t, src in W.WALLS.items():
        names = src if isinstance(src, tuple) else (src,)
        for name, suffix in zip(reversed(names), ('', 'E')):
            tex[f'WALL{t:02d}{suffix}'] = texture(name) if name else {k: near[c] for k, c in vs.wall(t).items()}
    for n, src in W.DOORS.items():
        tex[n] = texture(src)
        if n[4:] in ('LIFT', 'GOLD', 'SILV'):                    # the other side of the door
            tex[f'DOR{n[4:]}M'] = {(63 - x, y): c for (x, y), c in tex[n].items()}
    out, pn, td = [], [], []
    for name in ['SKY1', 'SKY2', 'SKY3'] + sorted(tex):
        if name in tex:
            w, h, px = 64, 64, tex[name]
        else:
            w, h, _ = texs[name]
            px = {(x, y): max(c, 0) for y, r in enumerate(H.compose(both, texs[name])) for x, c in enumerate(r)}
        lump = 'P' + name[:7]
        out.append((lump, patch(px, w, h)))
        td.append(struct.pack('<8sIhhIH', name.encode(), 0, w, h, 0, 1) + struct.pack('<hhHHH', 0, 0, len(pn), 1, 0))
        pn.append(lump)
    at, off = 4 + 4 * len(td), []
    for t in td:
        off.append(at)
        at += len(t)
    defs = [('TEXTURE1', struct.pack(f'<I{len(td)}I', len(td), *off) + b''.join(td)),
            ('PNAMES', struct.pack('<I', len(pn)) + b''.join(struct.pack('8s', p.encode()) for p in pn))]
    sprites = []
    for code, (_, src, kind) in W.OBJECTS.items():
        if src:
            w, h, left, top, px = H.patch_pixels(both.by[src])
            px = {(x, y): c for (x, y), c in px.items() if kind == 'hang' or y < top or h <= top}
        else:
            px, top = {k: near[c] for k, c in vs.static(code).items() if kind != 'hang' or k[1] < 32}, 64
        if code in SHADOWS:                                      # cross, chalice, crown: without the grey shadow beside them
            px = {k: c for k, c in px.items() if max(doom[c]) - min(doom[c]) > 8 or max(doom[c]) > 125}
        x0, x1 = min(x for x, _ in px), max(x for x, _ in px)
        # hanging: the picture's top is the ceiling and it reaches down to the floor (empty there); else cut to size
        y0, y1 = (0, HIGH - 1) if kind == 'hang' else (min(y for _, y in px), max(y for _, y in px))
        cut = {(x - x0, y - y0): c for (x, y), c in px.items() if y0 <= y <= y1}
        w, h = x1 - x0 + 1, y1 - y0 + 1
        sprites.append((W.lump(code), patch(cut, w, h, w // 2, h)))
    return out, defs, sprites


# ---- levels -------------------------------------------------------------------------------------------------------
def tc_offset(tc, objs, w):
    """Where the conversion put tile (0, 0): the shift under which most of its things sit on original objects."""
    pts = [struct.unpack_from('<hh', tc['THINGS'], i) for i in range(0, len(tc['THINGS']), 10)]
    st = [(i % w, i // w) for i, v in enumerate(objs) if 23 <= v <= 70]
    vote = collections.Counter((x - 64 * a - 32, y + 64 * b + 32) for x, y in pts for a, b in st)
    return vote.most_common(1)[0][0]


STEPS = ((1, 0), (1, -1), (0, -1), (-1, -1), (-1, 0), (-1, 1), (0, 1), (1, 1))       # the arrows 90-97, y downwards


def patrol(objs, w, start, d, free):
    """The arrows a patrol meets: {tile: direction}. Where the way ends in a wall he turns around."""
    p, seen, out = start, set(), {}
    while (p, d) not in seen:
        seen.add((p, d))
        v = objs[p[1] * w + p[0]]
        if 90 <= v <= 97 and p not in out:
            out[p] = v - 90
        d = out.get(p, d)
        q = (p[0] + STEPS[d][0], p[1] + STEPS[d][1])
        if free(q):
            p = q
        else:
            out[p] = d = d + 4 & 7
    return out


def level(number, tc, report, patrols):
    name, w, h, walls, objs = W.dos_map(number)
    T = lambda x, y: walls[y * w + x] if 0 <= x < w and 0 <= y < h else 1  # noqa: E731
    O = lambda x, y: objs[y * w + x] if 0 <= x < w and 0 <= y < h else 0   # noqa: E731
    ox, oy = tc_offset(tc, objs, w)
    door = lambda p: 90 <= T(*p) <= 101                                    # noqa: E731
    push = {(i % w, i // w) for i, v in enumerate(objs) if v == 98 and walls[i] < 90}
    start = next((i % w, i // w) for i, v in enumerate(objs) if 19 <= v <= 22)
    seen, todo = {start}, [start]
    while todo:
        x, y = todo.pop()
        for dx, dy in DIRS:
            q = (x + dx, y + dy)
            if q not in seen and (T(*q) >= 90 or q in push):
                seen.add(q)
                todo.append(q)
    push &= seen
    # rooms: joined open tiles; the end-of-episode tiles (99) are rooms of their own
    kind = lambda p: 'end' if O(*p) == 99 else 'floor'                      # noqa: E731
    sector_of, sectors = {}, []
    for p in sorted(seen):
        if p in sector_of or door(p) or p in push:
            continue
        k, todo = len(sectors), [p]
        sectors.append(['room', [p]])
        sector_of[p] = k
        while todo:
            x, y = todo.pop()
            for dx, dy in DIRS:
                q = (x + dx, y + dy)
                if q in seen and q not in sector_of and not door(q) and q not in push and kind(q) == kind(p):
                    sector_of[q] = k
                    sectors[k][1].append(q)
                    todo.append(q)
    for p in sorted(push):
        sector_of[p] = len(sectors)
        sectors.append(['secret', [p]])
    leaf, half = set(), {}
    for p in sorted(q for q in seen if door(q)):
        leaf.add(p)
        ew = T(*p) % 2 == 0                                                # even: you walk through it east/west
        for side in (-1, 1):
            q = (p[0] + side, p[1]) if ew else (p[0], p[1] + side)
            if q in sector_of and q not in push:
                half[p, side] = sector_of[q]
            else:                                                          # a secret wall or another door behind it
                half[p, side] = len(sectors)
                sectors.append(['room', [p]])

    # faces: (axis, line position, from, to, front sector, side the front is on, attributes)
    # axis 0: runs east-west (y fixed), axis 1: runs north-south (x fixed); map units, y downwards
    faces = []

    def face(axis, at, a, b, front, side, back=None, tex=None, up=None, special=0, unpeg=False, up2=None, own=None):
        faces.append(((axis, at, front, side, back, tex, up, special, unpeg, up2, own), a, b))

    def solid(p, q, front):
        """what a room shows towards the wall tile q"""
        ew = p[1] == q[1]
        t = T(*q)
        special = 0
        if t == 21 and ew:
            special = 51 if T(*p) == 107 else 11                           # the lift's switch: (secret) exit
        return dict(tex=W.wall_texture(t if t < 90 else 1, ew), special=special)

    for p in sorted(seen):
        x, y = p
        if door(p):
            t, ew = T(x, y), T(x, y) % 2 == 0
            a0 = 64 * (x if ew else y)
            c0 = 64 * (y if ew else x)
            sec = (half[p, -1], half[p, 1])
            for wall_at, side in ((c0, 1), (c0 + 64, -1)):                  # the two jambs, cut by the door
                for k in range(2):
                    face(0 if ew else 1, wall_at, a0 + 32 * k, a0 + 32 * k + 32, sec[k], side, tex='JAMB', unpeg=True)
            # the door: one line; it slides towards its first end (south or east, like the original)
            names = {92: 'GOLD', 93: 'GOLD', 94: 'SILV', 95: 'SILV', 100: 'LIFT', 101: 'LIFT'}
            pic = names.get(t, '')
            face(1 if ew else 0, a0 + 32, c0, c0 + 64, sec[ew], 1 if ew else -1, back=sec[not ew], own=p,
                 up=f'DOR{pic}M' if pic else 'DOORR', up2=f'DOOR{pic}' if pic else 'DOORL',
                 special={92: 27, 93: 27, 94: 26, 95: 26}.get(t, 1))
            for side in (-1, 1):                                           # an own half: open towards what is behind
                q = (x + side, y) if ew else (x, y + side)
                if q in seen and sector_of.get(q) != half[p, side] and q not in push and side == 1 and door(q):
                    face(1 if ew else 0, a0 + 64, c0, c0 + 64, half[p, 1], -1, back=half[q, -1])
                elif q not in seen:
                    face(1 if ew else 0, a0 + (64 if side > 0 else 0), c0, c0 + 64, half[p, side], -side, **solid(p, q, 0))
            continue
        me = sector_of[p]
        for dx, dy in DIRS:
            q = (x + dx, y + dy)
            axis = 1 if dx else 0
            at = 64 * (x + (dx > 0)) if dx else 64 * (y + (dy > 0))
            a = 64 * (y if dx else x)
            side = -(dx + dy)
            if q not in seen:
                face(axis, at, a, a + 64, me, side, **solid(p, q, me), unpeg=p in push)
            elif door(q):
                ew = T(*q) % 2 == 0
                if ew != bool(dx):                                         # beside a door: its frame
                    face(axis, at, a, a + 64, me, side, tex=W.wall_texture(1, bool(dx)))
                elif p in push:                                            # a secret wall right behind a door
                    face(axis, at, a, a + 64, half[q, -(dx + dy)], -side, back=me,
                         up=W.wall_texture(T(*p), bool(dx)), special=31)
            elif q in push and p not in push:
                face(axis, at, a, a + 64, me, side, back=sector_of[q], up=W.wall_texture(T(*q), bool(dx)), special=31)
            elif q in push and p in push and dx + dy > 0:
                tx = W.wall_texture(T(*q), bool(dx))
                face(axis, at, a, a + 64, me, side, back=sector_of[q], up=tx, special=31)
            elif q not in push and p not in push and sector_of[q] != me and kind(q) == 'end':
                face(axis, at, a, a + 64, me, side, back=sector_of[q], special=52)

    # join faces that go on in a straight line, then write them out
    groups = collections.defaultdict(list)
    for key, a, b in faces:
        groups[key].append((a, b))
    verts, vid, lines, sides = [], {}, [], bytearray()

    def vertex(X, Y):
        if (X, Y) not in vid:
            vid[X, Y] = len(verts)
            verts.append((ox + X, oy - Y))
        return vid[X, Y]

    def sidedef(off, up, mid, sec):
        sides.extend(struct.pack('<hh8s8s8sH', off % 64, 0, (up or '-').encode(), b'-', (mid or '-').encode(), sec))
        return len(sides) // 30 - 1
    for key in sorted(groups, key=repr):
        axis, at, front, side, back, tex, up, special, unpeg, up2, _ = key
        runs = []
        for a, b in sorted(groups[key]):
            if runs and runs[-1][1] == a and b - runs[-1][0] <= MAX_LINE:
                runs[-1][1] = b
            else:
                runs.append([a, b])
        for a, b in runs:
            # the front is on the right hand when walking from v1 to v2. y runs down in here.
            forward = (side > 0) == (axis == 1)
            forward = not forward
            p, q = ((a, at), (b, at)) if axis == 0 else ((at, a), (at, b))
            if not forward:
                p, q = q, p
            off = a if forward else -b
            s1 = sidedef(off, up, tex, front)
            s2 = sidedef(-b if forward else a, up2 or (up if sectors[back][0] == 'secret' == sectors[front][0] else None), None,
                         back) if back is not None else 0xFFFF
            fl = (4 if back is not None else 1) | (16 if unpeg else 0)
            if back is not None and 'secret' in (sectors[back][0], sectors[front][0]):
                fl |= 32                                                       # the automap shows a plain wall
            lines.append((vertex(*p), vertex(*q), fl, special, 0, s1, s2))

    # colours and light of each room: what the conversion has on most of its tiles
    sec_tc = [struct.unpack_from('<hh8s8sHHH', tc['SECTORS'], i) for i in range(0, len(tc['SECTORS']), 26)]
    out = bytearray()
    looks = {}
    for k, (what, tiles) in enumerate(sectors):
        c = collections.Counter()
        for x, y in tiles:
            s = sec_tc[bsp_sector(tc, ox + 64 * x + 32 + 9, oy - 64 * y - 32 - 9)]
            if s[3].rstrip(b'\0') != b'F_SKY1':
                c[s[2], s[3], s[4]] += 1
        looks[k] = c.most_common(1)[0][0] if c else None
    usual = collections.Counter(v for v in looks.values() if v).most_common(1)[0][0]
    for k, (what, _) in enumerate(sectors):
        f, c, light = looks[k] or usual
        out += struct.pack('<hh8s8sHHH', 0, HIGH if what == 'room' else 0, f, c, light, 9 if what == 'secret' else 0, 0)

    things, left = bytearray(), collections.Counter()
    arrows, walkers = {}, 0
    free = lambda p: p in seen and p not in push and (O(*p) not in W.OBJECTS or W.OBJECTS[O(*p)][2] != 'solid')  # noqa: E731
    for i, v in enumerate(objs):
        p = (i % w, i // w)
        if p not in seen or v == 0:
            continue
        ang, bits = 0, 7
        if 19 <= v <= 22:
            t, ang = 1, (90, 0, 270, 180)[v - 19]
        elif v in W.OBJECTS:
            t = W.FIXED + v
        elif W.enemy(v):
            (t, bits), ang = W.enemy(v), W.facing(v)
        else:
            if v not in range(90, 100):                                    # patrol turning points, secret walls
                left[v] += 1
            continue
        turn = ang // 90 if W.enemy(v) else 0                                   # see wolf_back.py
        walks = W.patrols(v)
        if walks:
            walkers += 1
            for (x, y), d in patrol(objs, w, p, 2 * turn, free).items():
                assert arrows.setdefault((x, y), d) == d, (number, x, y)
        things += struct.pack('<hhhHH', ox + 64 * p[0] + 32 + turn, oy - 64 * p[1] - 32 + walks, ang, t, bits)
    ends = sorted(p for p in seen if kind(p) == 'end')
    if ends:                                                                   # BJ waits behind the last door (wolf_cam.py)
        x, y = ends[len(ends) // 2]
        assert kind((x, y + 1)) == 'floor' and (x, y + 1) in seen and all((x, y - k) in seen for k in range(1, 6))
        things += struct.pack('<hhhHH', ox + 64 * x + 32, oy - 64 * (y + 1) - 32, 0, 71, 7)
    patrols.append(sorted([ox + 64 * x + 32 >> 6 & 63 | (oy - 64 * y - 32 >> 6 & 63) << 6, d] for (x, y), d in arrows.items()))
    lumps = dict(THINGS=bytes(things), LINEDEFS=b''.join(struct.pack('<7H', *l) for l in lines), SIDEDEFS=bytes(sides),
                 VERTEXES=b''.join(struct.pack('<hh', *v) for v in verts), SECTORS=bytes(out))
    lumps = nodebuild.build(lumps)
    st = lumps.pop('_stats')
    n = collections.Counter(struct.unpack_from('<H', things, i + 6)[0] >= W.FIXED for i in range(0, len(things), 10))
    over = [k for k, v, m in (('sectors', len(sectors), 205), ('lines', len(lines), 1118), ('vertexes', st['verts'], 1056),
                              ('objects', n[True], W.FIXED_BUDGET), ('guards', n[False] - 1, W.GUARD_BUDGET)) if v > m]
    report(f'floor {number:2} {name:14} sectors {len(sectors):3} lines {len(lines):4} vertexes {st["verts"]:4} segs '
           f'{st["segs"]:4} | doors {len(leaf):2} secret walls {len(push):3} | objects {n[True]:3} enemies {n[False] - 1:3}, {walkers:2} on patrol'
           f'{"  OVER: " + ", ".join(over) if over else ""}{f"  left out {dict(left)}" if left else ""}')
    return lumps


def main():
    maps_tc, tc = split_maps(read(W.TC))
    _, base = split_maps(read(W.DOOM2))
    tex, defs, sprites = pictures(base, tc)
    out, patrols = [], []
    for k, number in enumerate(W.MAPS):
        l = level(number, maps_tc[f'MAP{number:02d}'], print, patrols)
        out += [(W.MARKERS[k], b'')] + [(n, l[n]) for n in LUMPS]
    new = {n: d for n, d in tc if d and not n.startswith(('DS', 'D_'))}
    region, drop = None, {'TEXTURE1', 'TEXTURE2', 'PNAMES'}
    for n, d in base:
        if n in ('S_START', 'P_START', 'F_START'):
            region = n[0]
        if n in ('S_END', 'P_END', 'F_END'):
            if region == 'S':
                out += sprites
            region = None
        if region == 'P' and d or n in drop:
            continue
        out.append((n, new[n] if region in ('S', 'F') and n in new else d))
        if n == 'P_START':
            out += tex
    out += defs
    body, dirs = bytearray(), []
    for n, d in out:
        dirs.append((12 + len(body), len(d), n.encode()))
        body += d
    os.makedirs(os.path.dirname(W.WAD), exist_ok=True)
    json.dump(patrols, open(os.path.join(os.path.dirname(W.WAD), 'PATROLS.json'), 'w'))
    open(W.WAD, 'wb').write(struct.pack('<4sII', b'IWAD', len(out), 12 + len(body)) + body +
                            b''.join(struct.pack('<II8s', *x) for x in dirs))
    print(f'{W.WAD}: {len(out)} lumps, {len(tex)} wall pictures, {len(sprites)} objects')


if __name__ == '__main__':
    main()
