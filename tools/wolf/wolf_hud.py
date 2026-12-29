"""The status bar, BJ's face and the four weapons, from the player's own copy of the DOS game (VGAGRAPH and VSWAP), and
the colours for them. Run after wolf_wad.py and before doom2_art.py: it changes the 256 colours everything is drawn in.

The bar keeps the original's boxes in their order (floor, score, lives, face, health, ammo, keys, weapon), 216 pixels
wide instead of 320. Doom's palette has greens, pinks and browns no Wolfenstein picture uses; those slots get the bar's
blues, BJ's face and the guns' colours. Writes the picture data itself (raw 4 bit tiles) and build/wolf_hud.json."""
import collections
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'heretic')]
import heretic_art as H  # noqa: E402
from wolf_art import MENU, SHADES  # noqa: E402
import wolf_data as W  # noqa: E402
from iff import ILBM  # noqa: E402

FX = os.path.join(W.ROOT, 'doom2-fx')
FORK = os.path.join(W.ROOT, 'DOOM-FX-master', 'DOOM-FX-master_community_fork')
ART, DATA = os.path.join(FX, 'HD2/REALITY2/ART'), os.path.join(FX, 'HD2/REALITY2/DATA')
OUT = os.path.join(W.ROOT, 'build', 'wolf_hud.json')
GUNS_OUT = os.path.join(W.ROOT, 'build', 'wolf_guns')        # wolf_play.py puts them in the Cutter's folder
BODY = 151                                          # the bar's blue
# box: (x, width)
BOXES = {'floor': (0, 25), 'score': (25, 49), 'lives': (74, 23), 'face': (97, 25), 'health': (122, 30), 'ammo': (152, 24),
         'keys': (176, 10), 'weapon': (186, 30)}
# The original's lettering, redrawn for the narrow boxes: # bright, + the mid blue it rounds corners with
FONT = {
    'F': '#### #### #... #... ###. ###. #... #... #... #...', 'L': '#.. #.. #.. #.. #.. #.. #.. #.. ### ###',
    'O': '+##+ #++# #..# #..# #..# #..# #..# #..# #++# +##+', 'R': '###+ #++# #..# #..# ###+ ##+. #+#. #.#+ #.+# #..#',
    'S': '+##+ #++# #... #+.. +##. .+## ..+# ...# #++# +##+', 'C': '+##+ #++# #... #... #... #... #... #... #++# +##+',
    'E': '### ### #.. #.. ##. ##. #.. #.. ### ###', 'I': '# # # # # # # # # #',
    'V': '#..# #..# #..# #..# #..# #..# #++# +##+ .##. .++.', 'H': '#..# #..# #..# #..# #### #### #..# #..# #..# #..#',
    'A': '.++. .##. +##+ #++# #..# #..# #### #### #..# #..#', 'T': '#### #### .#+. .#+. .#+. .#+. .#+. .#+. .#+. .#+.',
    'M': '#...# ##.## ##### #+#+# #.#.# #.#.# #...# #...# #...# #...#'}
LIGHT, MID = 138, 140
BAR_W, BAR_H, TOP = 216, 32, 4                      # TOP: the DOS bar's row that is our first
KEY_COL = 22                                        # tile column of the keys
SCORE_X, DIGIT_Y, PITCH = 26, 12, 8
FACE, GRIN, GONE = 109, 131, 130                    # VGAGRAPH chunks: 7 x 3 faces, the gatling gun grin, dead
DIGITS, GUNS, GOLD, SILVER = 99, 91, 96, 97
STATUS = 86
if W.SPEAR:
    STATUS, FACE, GRIN, GONE, DIGITS, GUNS, GOLD, SILVER = 90, 119, 141, 140, 109, 101, 106, 107
# engine slot -> (its DOS frames, engine weapon number, Cutter file name)
WEAPONS = {'Fist': (0, 0, 'PUNG'), 'Pistol': (5, 1, 'PISG'), 'ShotGun': (10, 2, 'SHTG'), 'ChainGun': (15, 4, 'CHGG')}
SCALE = 2
LIMIT_OAM, LIMIT_ALL = 90, 204                      # sprites of one gun frame / of all its frames together


class Vga:
    def __init__(self):
        head, self.data, tree = (W.game_file(n) for n in ('VGAHEAD', 'VGAGRAPH', 'VGADICT'))
        self.off = [head[i] | head[i + 1] << 8 | head[i + 2] << 16 for i in range(0, len(head) - 2, 3)]
        self.nodes = [struct.unpack_from('<2H', tree, 4 * i) for i in range(255)]
        table = self.chunk(0)
        self.size = [struct.unpack_from('<2h', table, 4 * i) for i in range(len(table) // 4)]

    def chunk(self, i):
        n, = struct.unpack_from('<I', self.data, self.off[i])
        out, node = bytearray(), 254
        for byte in self.data[self.off[i] + 4:self.off[i + 1]]:
            for bit in range(8):
                v = self.nodes[node][byte >> bit & 1]
                if v < 256:
                    out.append(v)
                    node = 254
                    if len(out) == n:
                        return bytes(out)
                else:
                    node = v - 256
        return bytes(out)

    def pic(self, i):
        w, h = self.size[i - 3]
        d, q = self.chunk(i), w * h // 4
        return [[d[(x & 3) * q + y * (w // 4) + (x >> 2)] for x in range(w)] for y in range(h)]


def bar(vga):
    dos = vga.pic(STATUS)
    img = [[BODY] * BAR_W for _ in range(BAR_H)]
    for name, (x, w) in BOXES.items():
        for y in range(BAR_H):
            row = dos[TOP + y]
            img[y][x], img[y][x + w - 1] = row[9], row[41] if y < BAR_H - 1 else row[40]
            for k in range(1, w - 1):
                if y in (0, BAR_H - 1):             # the lit upper and the dark lower edge
                    img[y][x + k] = row[9 + round(k * 31 / (w - 1))]
        if name not in ('face', 'keys', 'weapon'):
            word = name.upper()
            at = x + 1 + (w - 1 - sum(len(FONT[c].split()[0]) + 1 for c in word)) // 2
            for c in word:
                rows = FONT[c].split()
                for y, row in enumerate(rows):
                    for k, v in enumerate(row):
                        if v != '.':
                            img[1 + y][at + k] = LIGHT if v == '#' else MID
                at += len(rows[0]) + 1
    for k in (4, 5):                                # the score's last two digits never change
        for y, row in enumerate(vga.pic(DIGITS)):
            for c, v in enumerate(row):
                if v != BODY:
                    img[DIGIT_Y + y][SCORE_X + PITCH * k + c] = v
    return img


def guns(vs, sprites):
    """-> {engine slot: [frame -> {(x, y): colour}]} on the Cutter's canvas"""
    out = {}
    for slot, (first, _, _) in WEAPONS.items():
        frames = []
        for k in range(5):
            px = vs.sprite(sprites - 20 + first + k)
            frames.append({(134 + SCALE * (x - 32) + a, 200 - SCALE * (64 - y) + b): c for (x, y), c in px.items()
                           for a in range(SCALE) for b in range(SCALE)})
        out[slot] = frames
    return out


def tiles(px):
    """How the Cutter will cut a frame, roughly: rows of 8 lines, each row's pieces starting at its first pixel"""
    best = None
    for off in range(8):
        n, cells = 0, []
        for top in range(-off, 208, 8):
            xs = sorted({x for x, y in px if top <= y < top + 8})
            end = -1
            for x in xs:
                if x > end:
                    end = x + 7
                    cells.append((x, top))
        if best is None or len(cells) < len(best):
            best = cells
    return best


def trim(frames):
    """Take the thinnest bits of the muzzle flashes away until the gun fits the engine's buffers."""
    while True:
        cut = [tiles(f) for f in frames]
        big = max(range(len(frames)), key=lambda i: len(cut[i]))
        if len(cut[big]) <= LIMIT_OAM and sum(map(len, cut)) <= LIMIT_ALL:
            return cut
        f = frames[big]
        x, y = min(cut[big], key=lambda c: sum((c[0] + a, c[1] + b) in f for a in range(8) for b in range(8)))
        for a in range(8):
            for b in range(8):
                f.pop((x + a, y + b), None)


def world_use(remap):
    """How many pixels of the game's pictures use each colour slot"""
    use = collections.Counter()
    w = H.Wad(W.WAD)
    play = ('POSS', 'SPOS', 'CPOS', 'SARG', 'TROO')
    boss = ('BOS2', 'SKEL', 'CYBR', 'HEAD', 'SKUL', 'SPID')
    for n, d in w.lumps:
        if n == 'WFLOOR' or n.startswith('WCEIL'):                              # one colour over large areas
            use[remap[d[0]]] += 200000
            continue
        k = 1 if n.startswith(play) or n[:5] == 'PWALL' or n[:2] in ('WH', 'WO') or n[:3] == 'PDO' else \
            .15 if n.startswith(boss) else 0
        if not k:
            continue
        try:
            px = H.patch_pixels(d)[4]
        except Exception:
            continue
        for c, m in collections.Counter(px.values()).items():
            use[remap[c]] += k * m * (5 if n[:2] in ('WH', 'WO') else 1)            # (as in wolf_art.py)
    return use


def near_colour(rl, rgb, slots=range(1, 256)):
    return min(slots, key=lambda k: H.rgb_dist(rgb, rl[k]))


def letters(vga, ink, shadow):
    """The engine's 8 x 8 letters (messages, the map's name) from the DOS game's small font, with a shadow"""
    f, out = vga.chunk(1), bytearray(64 * 64)
    high = struct.unpack_from('<h', f)[0]
    for c in range(33, 91):
        at, w = struct.unpack_from('<H', f, 2 + 2 * c)[0], f[514 + c]
        dots = [(x, y - 1) for y in range(high) for x in range(w) if f[at + y * w + x]]
        left = (7 - max(x for x, _ in dots)) // 2
        dots = {(x + left, y) for x, y in dots if y < 8 and x + left < 8}
        for x, y in {(x + 1, y + 1) for x, y in dots if x < 7 and y < 7} - dots:
            out[(c - 32) * 64 + 8 * y + x] = shadow
        for x, y in dots:
            out[(c - 32) * 64 + 8 * y + x] = ink
    return bytes(out)


def fit(rl, block, wanted, use, weight, taken):
    """Give a palette row the colours a picture needs: slots the rest of the game hardly uses change."""
    need = [(c, n) for c, n in wanted.items()]
    while True:
        have = [s for s in range(16 * block + 1, 16 * block + 16)]
        near = {c: sorted((H.rgb_dist(c, rl[s]), s) for s in have)[:2] for c, _ in need}
        if not any(d[0][0] for d in near.values()):
            return
        best = None
        for s in have:
            if s in taken:
                continue
            lost = min(H.rgb_dist(rl[s], rl[k]) for k in range(1, 256) if k != s) * use[s]
            worse = sum(n * (near[c][1][0] - near[c][0][0]) for c, n in need if near[c][0][1] == s)
            left = {c: near[c][1][0] if near[c][0][1] == s else near[c][0][0] for c, _ in need}
            for new, _ in need:
                gain = sum(n * max(0, left[c] - H.rgb_dist(c, new)) for c, n in need) - worse
                v = weight * gain - lost
                if v > 0 and (best is None or v > best[0]):
                    best = v, s, new
        if best is None:
            return
        rl[best[1]] = best[2]
        taken.add(best[1])


def write_colours(rl, old, changed):
    """BASERGB.RGB (14 palettes: normal, pain, bonus, suit) and COLOURMAPS (34 light levels) with the new slots"""
    base = bytearray(open(os.path.join(FORK, 'HD2/REALITY2/DATA/COLOUR/BASERGB.RGB'), 'rb').read())
    maps = bytearray(open(os.path.join(FORK, 'HD2/REALITY2/DATA/COLOUR/COLOURMAPS'), 'rb').read())
    changed = changed | {s for s in range(1, 256) if maps[s] == 0}              # Doom's double colours: never set up
    tint = [((0, 0, 0), 0)] + [((255, 0, 0), k / 9) for k in range(1, 9)] + \
           [((215, 186, 69), k / 8) for k in range(1, 5)] + [((0, 255, 0), 1 / 8)]
    for s in changed:
        for p, (t, k) in enumerate(tint):
            c = [round(a + (b - a) * k) for a, b in zip(rl[s], t)]
            struct.pack_into('<H', base, 512 * p + 2 * s, H.snes_colour(*c))
    memo = {}

    def near(c):
        if c not in memo:
            memo[c] = H.nearest_slot(c, rl)
        return memo[c]
    for k in range(34):
        for s in range(1, 256):
            i = 256 * k + s
            if s in changed:
                if k == 32:                         # the invulnerability sphere's black and white
                    g = 255 - round(.299 * rl[s][0] + .587 * rl[s][1] + .114 * rl[s][2])
                    maps[i] = near((g, g, g))
                else:
                    maps[i] = near(tuple(round(v * max(0, 1 - k / 32)) for v in rl[s])) if k else s
            elif maps[i] in changed:
                maps[i] = near(tuple(old[maps[i]]))
    green = [s for s in range(1, 256) if rl[s][1] > max(rl[s][0], rl[s][2]) + 14]
    dark = [s for s in range(1, 256) if max(rl[s]) < 12]                       # greens fade through greens, not browns
    teal = [s for s in range(1, 256) if min(rl[s][1], rl[s][2]) > rl[s][0] + 20 and abs(rl[s][1] - rl[s][2]) < 30]
    yellow = [s for s in range(1, 256) if min(rl[s][0], rl[s][1]) > rl[s][2] * 1.5 + 15 and abs(rl[s][0] - rl[s][1]) < 14]
    purple = [s for s in range(1, 256) if min(rl[s][0], rl[s][2]) > rl[s][1] * 1.5 + 14 and abs(rl[s][0] - rl[s][2]) < 14]
    red = [s for s in range(1, 256) if rl[s][0] > 2.5 * max(rl[s][1:]) + 14 and abs(rl[s][1] - rl[s][2]) < 12]
    for family in (green, teal, yellow, purple, red):
        for s in family:
            for k in range(1, 32):
                maps[256 * k + s] = near_colour(rl, tuple(v * (1 - k / 32) for v in rl[s]), family + dark)
    open(os.path.join(DATA, 'COLOUR/BASERGB.RGB'), 'wb').write(base)
    open(os.path.join(DATA, 'COLOUR/COLOURMAPS'), 'wb').write(maps)
    iff = ILBM.read(open(os.path.join(FORK, 'HD2/REALITY2/ART/BaseRGBReMap'), 'rb').read())
    iff.cmap = [tuple(c) for c in rl]
    open(os.path.join(ART, 'BaseRGBReMap'), 'wb').write(iff.write())


def tile_data(rows):
    """Rows of colour numbers (0-15) -> SNES 4 bit tiles, row by row"""
    out = bytearray()
    for ty in range(0, len(rows), 8):
        for tx in range(0, len(rows[0]), 8):
            for planes in ((0, 1), (2, 3)):
                for y in range(8):
                    for p in planes:
                        out.append(sum((rows[ty + y][tx + x] >> p & 1) << (7 - x) for x in range(8)))
    return bytes(out)


def main():
    vga, vs, dos = Vga(), W.VSwap(), W.palette()
    _, first, sound = struct.unpack_from('<3H', W.game_file('VSWAP'))
    old = [tuple(c) for c in ILBM.read(open(os.path.join(FORK, 'HD2/REALITY2/ART/BaseRGBReMap'), 'rb').read()).cmap]
    play = H.Wad(W.WAD).by['PLAYPAL']               # the engine's colours, some changed for our pictures (wolf_art.py)
    rl = [old[0]] + [tuple(play[3 * i:3 * i + 3]) for i in range(1, 256)]
    seen, use = world_use(range(256)), collections.Counter()
    for s, n in seen.items():
        for k, share in SHADES:                                               # further away it is darker
            use[near_colour(rl, tuple(v * k for v in rl[s]))] += n * share

    img, weapons = bar(vga), guns(vs, sound)
    cuts = {n: trim(f) for n, f in weapons.items()}
    keys = {n: vga.pic(c) for n, c in (('gold', GOLD), ('silver', SILVER))}
    faces = [GONE, GRIN, GRIN] + [FACE] * 5 + [FACE + k for k in range(21)] + [FACE] * 3
    pics = {c: vga.pic(c) for c in set(faces)}
    digits = [vga.pic(DIGITS + d) for d in range(10)]
    count = lambda rows, k=1: collections.Counter({c: n * k for c, n in collections.Counter(  # noqa: E731
        v for r in rows for v in r).items()})
    colours = lambda n: collections.Counter({dos[c]: v for c, v in n.items()})  # noqa: E731

    taken = {129}                                   # the engine's black: the automap is cleared with it
    n = count(img, .4)
    for k in keys.values():
        n += count(k, 6)
    fit(rl, 7, colours(n), use, 40, taken)
    n = collections.Counter()
    for c, p in pics.items():
        n += count(p, .25 if c != FACE else 1)
    fit(rl, 8, colours(n), use, 6, taken)
    n = sum((count(d) for d in digits), collections.Counter())
    del n[BODY]
    fit(rl, 14, colours(n), use, 40, taken)
    rows = {}
    for slot in ('ChainGun', 'Pistol', 'ShotGun', 'Fist'):
        n = collections.Counter()
        for k, f in enumerate(weapons[slot]):
            n += collections.Counter({c: v * (2 if k == 0 else 1) / 4 for c, v in collections.Counter(f.values()).items()})
        n = collections.Counter({c: 6 * v ** .6 for c, v in n.items()})     # small spots of colour (a flash) count too
        n = colours(n)
        best = None
        for b in (10, 11, 12, 13, 15):
            if b in rows.values():
                continue
            r2, t2 = list(rl), set(taken)
            fit(r2, b, n, use, 10, t2)
            err = sum(m * min(H.rgb_dist(c, r2[s]) for s in range(16 * b + 1, 16 * b + 16)) for c, m in n.items())
            err += sum(min(H.rgb_dist(rl[s], r2[k]) for k in range(1, 256)) * use[s] for s in t2 - taken)
            if best is None or err < best[0]:
                best = err, b, r2, t2
        rows[slot], rl, taken = best[1], best[2], best[3]
    # greens for the mutants and mossy walls in the dark, teals for the steel walls, in the least missed slots
    for c in ((23, 47, 17), (39, 83, 29), (0, 30, 30), (0, 46, 46)):
        if c[0] == 0 and any(abs(r - c[0]) + abs(g - c[1]) + abs(b - c[2]) < 10 for r, g, b in rl):
            continue                                # there is one already
        free = [s for s in range(48, 256) if s not in taken and s not in MENU and s // 16 not in {7, 8, 14, *rows.values()}]
        s = min(free, key=lambda s: min(H.rgb_dist(rl[s], rl[k]) for k in range(1, 256) if k != s) * use[s])
        print(f'dark {c} takes slot {s} {rl[s]} (used {use[s]:.0f} times)')
        rl[s] = c
        taken.add(s)
    changed = {s for s in range(256) if rl[s] != old[s]}
    write_colours(rl, old, changed)
    font = letters(vga, near_colour(rl, (255, 255, 255)), 129)
    open(os.path.join(DATA, 'ART', 'rlfont.def0'), 'wb').write(font)

    def slot(c, block, memo={}):
        if (c, block) not in memo:
            memo[c, block] = min(range(1, 16), key=lambda k: H.rgb_dist(dos[c], rl[16 * block + k]))
        return memo[c, block]

    def save(name, rows_):
        open(os.path.join(DATA, 'ART', name + '.def0'), 'wb').write(tile_data(rows_))
    os.makedirs(os.path.join(DATA, 'ART'), exist_ok=True)
    save('Status', [[slot(c, 7) for c in r] for r in img])
    sheet = [[0] * 192 for _ in range(128)]
    for k, c in enumerate(faces):
        for y in range(32):
            for x in range(24):
                sheet[k // 8 * 32 + y][k % 8 * 24 + x] = slot(pics[c][y][x], 8)
    save('StatFaces', sheet)
    sheet = [[0] * 160 for _ in range(16)]
    for d, p in enumerate(digits):
        for y in range(16):
            for x in range(8):
                if p[y][x] != BODY:
                    sheet[y][16 * d + x] = slot(p[y][x], 14)
    save('StatNum', sheet)
    sheet = [[0] * 48 for _ in range(8)]            # 6 tiles: silver upper, lower half, gold, (red: unused)
    for k, (n, top) in enumerate((('silver', 16), ('gold', 0))):
        for y in range(16):
            for x in range(8):
                c = img[top + y][8 * KEY_COL + x]
                if 0 < x and keys[n][y][x - 1 if x > 1 else x] != BODY and 1 < top + y < 31:
                    c = keys[n][y][x - 1]
                sheet[y % 8][16 * k + 8 * (y // 8) + x] = slot(c, 7)
    save('StatKeys', sheet)
    sheet = [[0] * 256 for _ in range(16)]
    dark = min(range(1, 16), key=lambda k: sum(rl[16 * 9 + k]))
    for _, (_, number, _) in WEAPONS.items():
        p = vga.pic(GUNS + min(number, 3))
        for y in range(14):
            for x in range(28):
                box = [p[b][a] for b in range(y * 24 // 14, ((y + 1) * 24 + 13) // 14)
                       for a in range(x * 48 // 28, ((x + 1) * 48 + 27) // 28)]
                if 2 * sum(c != BODY for c in box) >= len(box):
                    sheet[1 + y][32 * number + x] = dark
    save('StatArms', sheet)

    for name, (_, _, file) in WEAPONS.items():
        d = os.path.join(GUNS_OUT, name)
        os.makedirs(d, exist_ok=True)
        cmap = [rl[16 * rows[name] + k] for k in range(16)]
        cmap[0] = next(c for c in ((255, 0, 255), (0, 255, 255)) if c not in cmap[1:])
        for k, f in enumerate(weapons[name]):
            px = bytearray(320 * 256)
            for (x, y), c in f.items():
                if 0 <= y < 200:
                    px[320 * y + x] = slot(c, rows[name])
            open(os.path.join(d, f'{file}{"ABCDE"[k]}0.LBM'), 'wb').write(ILBM(320, 256, bytes(px), cmap + [(0, 0, 0)] * 240).write())
    # the map: blue walls, brown doors, the player white. Walls: only slots the drawing code can load twice over
    wall = [k for k in range(1, 256) if (k >> 6) in (0, 3)]
    lines = {n: near_colour(rl, c, wall) for n, c in (('Red', (64, 64, 255)), ('Brown', (150, 90, 55)), ('Yellow', (215, 135, 80)),
                                                      ('Blue', (100, 100, 255)), ('Gray', (136, 136, 136)), ('Green', (255, 255, 255)))}
    print('automap colours', {n: (s, rl[s]) for n, s in lines.items()})
    json.dump({'rows': rows, 'changed': sorted(changed), 'automap': lines}, open(OUT, 'w'))
    print('colours changed:', len(changed), 'of 256; palette rows', rows)
    for n, c in cuts.items():
        print(f'{n}: sprites per frame', [len(x) for x in c], 'together', sum(map(len, c)))


if __name__ == '__main__':
    main()
