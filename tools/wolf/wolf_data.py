"""Reads the player's own Wolfenstein 3D files: levels (MAPHEAD/GAMEMAPS), pictures (VSWAP), and the object table
that says what every object code of the original maps becomes on the SNES. No game data is stored in here."""
import os
import re
import struct

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
SRC = os.environ.get('WOLF_SRC') or (ROOT if os.path.isdir(os.path.join(ROOT, 'WOLFENSTEIN')) else os.path.join(ROOT, '..'))
GAME = os.environ.get('WOLF_GAME', 'original')              # which cartridge: original, nocturnal or spear
NOCTURNAL, SPEAR = GAME == 'nocturnal', GAME == 'spear'     # the Nocturnal Missions, Spear of Destiny
BIG = NOCTURNAL or SPEAR                                    # bigger floors: bigger tables, packed tighter
DOS = os.path.join(SRC, 'WOLFENSTEIN', 'DOS', 'Spear of Destiny' if SPEAR else 'Wolfenstein 3D')
ENDING = '.SOD' if SPEAR else '.WL6'                        # of the game's files
DOOM2 = os.path.join(SRC, 'Doom II', 'DOOM2.WAD')           # optional: the walls and doors id shaded again for Doom II
ENHANCED = os.path.isfile(DOOM2) and not os.environ.get('WOLF_CLASSIC')
TITLE = os.environ.get('WOLF_TITLE', '')                                     # a picture of your own for the title screen
WAD = os.path.join(ROOT, 'build', 'WOLF.WAD')
BASE = os.path.join(ROOT, 'build', 'BASE.WAD')              # wolf_base.py
MAPS = [int(n) for n in os.environ.get('WOLF_FLOORS', '').split()] or [*(range(31, 61) if NOCTURNAL else range(1, 22) if SPEAR else range(1, 31))]     # its floors, in slot order
FIRST = 3 if NOCTURNAL else 0                               # episodes before this cartridge's first one
SLOTS = [f'E{k // 9 + 1}M{k % 9 + 1}' for k in range(30)]   # the engine's level slots (the last three are ours: wolf_slots.py)
MARKERS = [f'MAP{41 + k}' for k in range(len(MAPS))]        # in our WAD; numbers that mean nothing to the Doom II tools
FIXED = 5000                               # thing number in our WAD = FIXED + object code of the original map
# Objects per level (rle.i): the engine's tables, and how many of them the levels may use at one skill. Doom-FX has
# 180 and 100. Measured in the busiest halls: no objects at all 11.1 frames a second, 172 of them 10.6, all of them
# 10.5, and all the guards of the hardest skill 10.4: the walls cost the time, only the 28 nearest objects are drawn.
MAX_FIXED = int(os.environ.get('WOLF_MAX_FIXED', 408 if BIG else 372))
MAX_MOVABLE = int(os.environ.get('WOLF_MAX_MOVABLE', 170 if SPEAR else 166 if NOCTURNAL else 132))
MAX_LINES, MAX_VERTEXES = (1296, 1336) if SPEAR else (1264, 1336) if NOCTURNAL else (1118, 1056)       # Doom-FX has 1118 and 1056
# The engine lists every wall in the direction of view, hidden or not (14 bytes each, 6 for each area). Too many: the
# nearest are missing. The list of the walls really seen lies before it; 37 was the most, so 100 do instead of 168.
MAX_SEEN, MAX_AHEAD = 100, 23352
FIXED_BUDGET = int(os.environ.get('WOLF_FIXED', MAX_FIXED - 8))
GUARD_BUDGET = int(os.environ.get('WOLF_GUARDS', MAX_MOVABLE - 20))     # 16 stay free for drops, plus the player

# Partition rules for nodebuild.py. The maps are grids: cuts that run along many walls leave 12 % fewer nodes.
NODE_RULES = ((24, 3, .02), (32, 8, .05), (24, 4, .1)) if BIG else (None,)

# ---- objects ------------------------------------------------------------------------------------------------
# code: (name, kind)
# kind: 'solid' / 'open' (walk through) / 'hang' (at the ceiling, never solid) / 'item:<engine item slot>'
OBJECTS = {
    23: ('puddle', 'open'), 24: ('green barrel', 'solid'),
    25: ('table and chairs', 'solid'), 26: ('floor lamp', 'solid'),
    27: ('chandelier', 'hang'), 28: ('hanged man', 'hang'),
    29: ('dog food', 'item:HealthBonus'), 30: ('pillar', 'solid'),
    31: ('tree', 'solid'), 32: ('skeleton', 'open'), 33: ('sink', 'solid'),
    34: ('plant', 'solid'), 35: ('urn', 'solid'), 36: ('table', 'solid'),
    37: ('ceiling lamp', 'hang'), 38: ('hanging pans', 'hang'), 39: ('armor', 'solid'),
    40: ('cage', 'hang'), 41: ('cage with skeleton', 'hang'), 42: ('bones', 'open'),
    43: ('gold key', 'item:YellowKeyCard'), 44: ('silver key', 'item:BlueKeyCard'),
    45: ('bed', 'solid'), 46: ('basket', 'open'), 47: ('dinner', 'item:StimPak'),
    48: ('first aid', 'item:Medikit'), 49: ('clip', 'item:Clip'),
    50: ('machine gun', 'item:RocketLauncher'), 51: ('gatling gun', 'item:ChainGun'),
    52: ('cross', 'item:ArmorBonus'), 53: ('chalice', 'item:ArmorGreen'),
    54: ('chest', 'item:ArmorBlue'), 55: ('crown', 'item:BackPack'),
    56: ('one up', 'item:SoulSphere'), 57: ('gibs', 'open'), 58: ('barrel', 'solid'),
    59: ('well', 'solid'), 60: ('dry well', 'solid'), 61: ('blood', 'open'),
    62: ('flag', 'solid'), 64: ('bones 2', 'open'), 65: ('bones 3', 'open'),
    66: ('bones 4', 'open'), 67: ('hanging pots', 'hang'), 68: ('stove', 'solid'),
    69: ('spears', 'solid'), 70: ('vines', 'open'), 124: ('dead guard', 'open')}
# 63 (the "Call Apogee" spot) is left out on purpose.
if BIG:
    del OBJECTS[124]                       # nobody lies there dead
if SPEAR:                                  # other pictures under some of the numbers, and four more
    OBJECTS.update({33: ('gibs on a pole', 'solid'), 38: ('gibs 2', 'solid'), 45: ('gibs 3', 'solid'), 63: ('red lamp', 'hang'),
                    67: ('gibs 4', 'solid'), 71: ('marble pillar', 'solid'), 72: ('box of clips', 'item:AmmoBox'),
                    73: ('truck', 'solid'), 74: ('the Spear', 'item:Berserk')})
SECRET_WAYS = ((4, 19, 5), (12, 20, 13)) if SPEAR else ((33, 40, 34), (45, 50, 46), (53, 60, 54)) if NOCTURNAL else ((1, 10, 2), (11, 20, 12), (27, 30, 28))     # from, secret floor, back to
DECOR = [c for c in OBJECTS if not OBJECTS[c][1].startswith('item')]
ITEMS = {c: OBJECTS[c][1][5:] for c in OBJECTS if OBJECTS[c][1].startswith('item')}


def lump(code):
    """Our sprite lump for an object: WH.. hangs (keeps its empty lower part), WO.. stands on the floor."""
    return ('WH' if OBJECTS[code][1] == 'hang' else 'WO') + f'{code:03d}A'


# enemies: first code of the block present on every skill; +36 from normal on, +72 hard only
ENEMIES = [(108, 8, 3004), (116, 8, 65), (126, 8, 9), (134, 8, 3002)]     # guard, officer, SS, dog (standing, patrolling)
MUTANT = 216                                                               # +18 / +36
BOSSES = {214: 69, 196: 66, 178: 16, 160: 3005, 224: 3006, 225: 3006, 226: 3006, 227: 3006}
if NOCTURNAL:                              # Hans and one ghost are on its last secret floor
    BOSSES = {214: 69, 215: 66, 197: 7, 179: 16, 224: 3006}                # Hans, Otto Giftmacher, Gretel, General Fettgesicht


# Spear of Destiny's own pictures: engine name -> (name in our WAD, numbers of the DOS sprites)
SPEAR_ART = {
    'Trans': ('TRAN', (326, 327, 328, 330, 331, 332, 334, 335, 336, 333)),                               # walks, shoots, falls, lies
    'Wilhelm': ('WILH', (337, 338, 339, 341, 342, 343, 344, 345, 346, 347, 348)),
    'Uber': ('UBER', (349, 350, 351, 353, 354, 355, 356, 357, 358, 359, 360, 361)),
    'Knight': ('DKNI', (362, 363, 364, 366, 367, 368, 369, 370, 371, 372, 373, 374, 376)),
    'Angel': ('ANGE', (385, 386, 387, 389, 390, 391, 392, 393, 394, 395, 396, 397, 398, 399, 400)),
    'Spectre': ('SPEC', (377, 378, 379, 380, 381, 382, 383, 384)), 'Spark': ('SPRK', (322, 323, 324, 325))}
if SPEAR:                                  # Trans Grosse, Barnacle Wilhelm, the Ubermutant, the Death Knight, the Angel; Spectres
    BOSSES = {125: 69, 143: 66, 142: 7, 161: 16, 107: 3005, 106: 3006}


def enemy(code):
    """-> (Doom thing number, skill bits) or None"""
    for add, bits in ((0, 7), (36, 6), (72, 4)):
        for first, n, thing in ENEMIES:
            if first + add <= code < first + add + n:
                return thing, bits
    for add, bits in ((0, 7), (18, 6), (36, 4)):
        if MUTANT + add <= code < MUTANT + add + 8:
            return 3001, bits
    return (BOSSES[code], 7) if code in BOSSES else None


def patrols(code):
    """1 if this enemy walks along the arrows of the map, 0 if he stands"""
    return int(any(first + add + 4 <= code < first + add + 8 for adds, posts in
                   (((0, 36, 72), [f for f, _, _ in ENEMIES]), ((0, 18, 36), [MUTANT])) for first in posts for add in adds))


def label(number):
    """What the map calls a floor"""
    return f'FLOOR {number}' if SPEAR else f'EPISODE {(number - 1) // 10 + 1} FLOOR {(number - 1) % 10 + 1}'


def facing(code):
    """The way an enemy looks at the start: 0 east, 90 north, 180 west, 270 south (bosses: 0)"""
    for adds, posts in (((0, 36, 72), [f for f, _, _ in ENEMIES]), ((0, 18, 36), [MUTANT])):
        for first in (f + a for a in adds for f in posts):
            if first <= code < first + 8:
                return (code - first) % 4 * 90
    return 0


# ---- walls: number in the original map -> id's shaded version in DOOM2.WAD, or None (the DOS picture)
# The look-alikes are one picture: grey stone 1 = 2 = 27, blue stone 8 = 9, mossy stone 24 = 26.
SAME = {2: 1, 27: 1, 9: 8, 26: 24}
WALLS = {1: 'ZZWOLF1', 3: 'ZZWOLF3', 4: 'ZZWOLF4', 5: None, 6: 'ZZWOLF2', 7: None, 8: 'ZZWOLF9', 10: 'ZZWOLF6', 11: 'ZZWOLF7',
         12: 'ZZWOLF5', 13: None, 14: None, 15: None, 16: None, 17: 'ZZWOLF11', 18: 'ZZWOLF13', 19: None, 20: 'ZZWOLF12',
         21: None, 22: None, 23: None, 24: None, 25: None, 28: None}
TWO_SIDED = (14, 21, 28)                       # other pictures on the walls that run north to south
if NOCTURNAL:
    del WALLS[22]
    SAME.update({39: 35, 45: 44, 46: 42})     # (39: one small crack in the grey bricks. Next, if room is short: 49 = 4)
    WALLS.update({t: None for t in range(29, 50) if t not in SAME})
    TWO_SIDED += (41,)
if SPEAR:                                      # ... and the brown stones 50 = 51, rocks 54 = 55, the wall under the sky 58 = 59,
    SAME.update({39: 35, 45: 44, 46: 42, 51: 50, 55: 54, 59: 58,           # rock with blood 30-32, blue panels 36 = 34
                 31: 30, 32: 30, 36: 34,                                  # (next, if room is short: 40 = 34)
                 25: 19})                                                  # blood on purple
    if ENHANCED:                               # (no room for these two next to Doom II's)
        SAME.update({37: 35, 60: 21})                                      # vent, steel
    WALLS.update({t: None for t in range(29, 64) if t not in SAME and t not in (43, 61)})
    del WALLS[13]
    TWO_SIDED += (41,)
SIGNS = (14, 28, 41) if BIG else ()       # the "Verboten!" signs all become "Achtung!" (the picture ending in E)
_D = 64 if SPEAR else 50
DOORS = {'DOORL': ('ZDOORF1', _D), 'DOORR': ('ZDOORB1', _D), 'DOORLIFT': ('ZELDOOR', _D + 2), 'JAMB': ('ZZWOLF10', _D + 1),
         'DOORGOLD': (None, _D + 3), 'DOORSILV': (None, _D + 3)}                       # (shaded, number of the DOS wall)


def wall_texture(t, ew):
    two = ew and t in TWO_SIDED                 # (steel 60 = 21, but never its lift switch)
    t = SAME.get(t, t)
    if t not in WALLS:
        t = 1
    return f'WALL{t:02d}' + ('E' if t in SIGNS or two else '')


# ---- files ----------------------------------------------------------------------------------------------------
def _carmack(b):
    n, o, i = struct.unpack_from('<H', b)[0] // 2, [], 2
    while len(o) < n:
        lo, hi = b[i], b[i + 1]
        if hi in (0xA7, 0xA8) and lo == 0:
            o.append(b[i + 2] | hi << 8)
            i += 3
        elif hi in (0xA7, 0xA8):
            s = len(o) - b[i + 2] if hi == 0xA7 else b[i + 2] | b[i + 3] << 8
            i += 3 if hi == 0xA7 else 4
            for k in range(lo):
                o.append(o[s + k])
        else:
            o.append(lo | hi << 8)
            i += 2
    return o


def _rlew(w, tag):
    n, o, i = w[0] // 2, [], 1
    while len(o) < n:
        if w[i] == tag:
            o += [w[i + 2]] * w[i + 1]
            i += 3
        else:
            o.append(w[i])
            i += 1
    return o


def game_file(name):
    with open(os.path.join(DOS, name + ENDING), 'rb') as f:
        return f.read()


def dos_map(number):
    """-> (name, width, height, walls, objects), both planes as flat lists"""
    h, g = game_file('MAPHEAD'), game_file('GAMEMAPS')
    tag, = struct.unpack_from('<H', h)
    p = struct.unpack_from('<3i3H2H16s', g, struct.unpack_from('<i', h, 4 * number - 2)[0])
    planes = [_rlew(_carmack(g[p[k]:p[k] + p[3 + k]]), tag) for k in (0, 1)]
    if SPEAR:
        if number == 20:
            _close_ends(*planes, p[6], SHORTER)
        return p[8].split(b'\0')[0].decode(), p[6], p[7], *planes
    if number == 18:
        _small_maze(*planes, p[6])
    if number == 27:
        _short_maze(*planes, p[6])
    return p[8].split(b'\0')[0].decode(), p[6], p[7], *planes


# Spear of Destiny floor 20 has 1651 lines, a third more than the engine holds. The dead ends of its two mazes are closed;
# what lay in them moves to the nearest free tile. Its zigzag corridors become slanted walls (wolf_wad.py: slanted).
SHORTER = ((0, 14, 38, 31), (0, 34, 38, 57))
SLANTED = (20,) if SPEAR else ()


def _close_ends(walls, objs, w, areas):
    near, full = (1, -1, w, -w), set()

    def place(i):
        """the nearest free tile, or None: then this end stays"""
        seen, todo = {i}, [i]
        for k in todo:
            if k != i and walls[k] >= 106 and not objs[k]:
                return k
            new = [k + e for e in near if walls[k + e] >= 90 and k + e not in seen]
            seen.update(new)
            todo += new
        return None
    while True:
        ends = [i for i in range(len(walls)) if walls[i] >= 106 and any(a <= i % w <= c and b <= i // w <= d for a, b, c, d in areas)
                and i not in full and not 19 <= objs[i] <= 22 and sum(walls[i + e] >= 90 for e in near) == 1
                and not any(objs[i + e] == 98 or 90 <= walls[i + e] < 106 for e in near)]
        if not ends:
            return
        for i in ends:
            if sum(walls[i + e] >= 90 for e in near) != 1:
                continue
            if objs[i]:
                k = place(i)
                if k is None:
                    full.add(i)
                    continue
                objs[k] = objs[i]
            walls[i], objs[i] = next(walls[i + e] for e in near if walls[i + e] < 90), 0


# Episode 2 floor 8: the original's maze is 175 little cells behind 176 secret walls (433 rooms and 2194 lines with the
# rest of the floor, twice what the engine holds). 17 cells near its entrance stay. Every bonus of the whole maze is in
# them; the two Hans Grosses, who stood in its farthest cells, are SS guards here.
MAZE_SECRET = {(27, 55), (25, 57), (24, 56), (21, 58), (22, 54), (21, 53), (18, 55), (12, 55), (15, 58), (26, 54), (26, 48)}
MAZE_OPEN = {(22, 57), (20, 54), (15, 56), (17, 57), (12, 59), (25, 51)}
MAZE_THINGS = {(20, 59): 56, (10, 55): 56, (10, 56): 56, (10, 58): 56, (10, 59): 56, (25, 46): 56, (25, 47): 56,
               (11, 55): 52, (11, 58): 52, (26, 46): 52, (26, 59): 49, (13, 59): 126, (26, 49): 126}


def _small_maze(walls, objs, w):
    for i, v in enumerate(objs):
        x, y = i % w, i // w
        maze = x <= 27 and (y >= 28 or x <= 17) or y <= 6 and x <= 39
        if (x, y) in MAZE_OPEN:
            walls[i], objs[i] = walls[i - 1] if walls[i - 1] >= 106 else walls[i - w], 0
        elif v == 98 and maze and (x, y) not in MAZE_SECRET or maze and (v == 63 or v == 56 or v == 52 or v == 49 or enemy(v)):
            objs[i] = 0
        if (x, y) in MAZE_THINGS:
            objs[i] = MAZE_THINGS[x, y]


# Episode 3 floor 7: behind the secret wall at (48, 25) lie 910 tiles of empty corridors, 263 steps to the lift to the
# secret floor. Here a short hallway leads there: the far end (treasures, second secret wall, lift) moved next to it.
END_MOVE = 54


def _short_maze(walls, objs, w):
    at = lambda x, y: y * w + x  # noqa: E731
    maze, todo = set(), [(49, 25)]
    while todo:                                     # everything reached from behind the wall, up to doors and walls
        x, y = todo.pop()
        if (x, y) not in maze and walls[at(x, y)] >= 102:
            maze.add((x, y))
            todo += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    floor, stone = walls[at(49, 25)], walls[at(48, 25)]
    end = {(x, y): (walls[at(x, y)], objs[at(x, y)]) for y in range(21, 38) for x in range(1, 9)
           if (x, y) in maze or (x, y) in ((3, 24), (3, 23), (4, 23), (5, 23),       # the second secret wall,
                                               (6, 23), (7, 23), (7, 22), (8, 23), (7, 24))}   # the way to the lift
    for x, y in [*maze, *end]:
        walls[at(x, y)], objs[at(x, y)] = stone, 0
    keep = {(49, 25), (50, 25)} | {(x, y) for x in range(49, 55) for y in range(26, 30)}
    hall = [(52, y) for y in range(18, 26)] + [(x, 18) for x in range(53, 56)] + [(55, y) for y in range(19, 22)]
    for x, y in [*keep, *hall]:
        walls[at(x, y)] = floor
    for (x, y), (a, b) in end.items():
        if x != 3 or y not in (21, 22):             # a dead end of the old maze
            walls[at(x + END_MOVE, y)], objs[at(x + END_MOVE, y)] = a, b


class VSwap:
    def __init__(self):
        d = game_file('VSWAP')
        n, self.first, sounds = struct.unpack_from('<3H', d)
        self.bj = sounds - 28                       # BJ running and jumping; behind him four weapons, 5 pictures each
        off = struct.unpack_from(f'<{n}I', d, 6)
        size = struct.unpack_from(f'<{n}H', d, 6 + 4 * n)
        self.page = lambda i: d[off[i]:off[i] + size[i]]

    def wall(self, t, side=0):
        """Wall number t; side 1: the picture for the walls that run the other way, usually the same drawn darker"""
        b = self.page(2 * (t - 1) + side)
        return {(x, y): b[64 * x + y] for x in range(64) for y in range(64)}

    def static(self, code):
        """The picture of object `code` -> {(x, y): colour} on a 64x64 field"""
        return self.sprite(self.first + 2 + code - 23)

    def sprite(self, page):
        b, px = self.page(page), {}
        left, right = struct.unpack_from('<2H', b)
        for x in range(left, right + 1):
            q = struct.unpack_from('<H', b, 4 + 2 * (x - left))[0]
            while struct.unpack_from('<H', b, q)[0]:
                end, at, start = struct.unpack_from('<HhH', b, q)
                for y in range(start // 2, end // 2):
                    px[x, y] = b[at + y]
                q += 6
        return px


def unpacked(d):
    """A DOS program as it lies in memory. id packed WOLF3D.EXE with LZEXE (0.90 or 0.91); anything else comes back as it is."""
    if d[:2] != b'MZ' or d[28:32] not in (b'LZ09', b'LZ91'):
        return d
    try:
        head, stub = struct.unpack_from('<H', d, 8)[0], struct.unpack_from('<H', d, 22)[0]
        size, = struct.unpack_from('<H', d, (head + stub) * 16 + 8)                 # of the packed part, in paragraphs
        at = (head + stub - size) * 16
        bits, left, out = struct.unpack_from('<H', d, at)[0], 16, bytearray()
        at += 2

        def bit():
            nonlocal bits, left, at
            b = bits & 1
            bits, left = bits >> 1, left - 1
            if not left:
                bits, left = d[at] | d[at + 1] << 8, 16
                at += 2
            return b
        while True:
            if bit():
                out.append(d[at])
                at += 1
                continue
            if bit():
                back, n = d[at] | (d[at + 1] & 0xF8) << 5 | 0xE000, (d[at + 1] & 7) + 2
                at += 2
                if n == 2:
                    n = d[at] + 1
                    at += 1
                    if n == 1:
                        return bytes(out)
                    if n == 2:                                                      # only a new memory segment
                        continue
            else:
                n = bit() * 2
                n += bit() + 2
                back = d[at] | 0xFF00
                at += 1
            for _ in range(n):
                out.append(out[back - 0x10000])
    except (IndexError, struct.error):
        return d


def programs(folder=None):
    """The player's copies of the program, unpacked"""
    folder = folder or DOS
    for f in sorted(os.listdir(folder)):
        p = os.path.join(folder, f)
        if f.lower().endswith('.exe') and os.path.getsize(p) < 20_000_000:
            yield unpacked(open(p, 'rb').read())


def ceilings(levels=60, folder=None):
    """The ceiling colour of each level (1-60), from the player's own copy of the program."""
    first = [0x1D] * 9 + [0xBF, 0x4E, 0x4E, 0x4E, 0x1D, 0x8D, 0x4E, 0x1D, 0x2D]      # how the table begins
    if SPEAR:
        first, levels = [0x6F, 0x4F, 0x1D, 0xDE, 0xDF, 0x2E, 0x7F, 0x9E, 0xAE, 0x7F], 21
    for d in programs(folder):
        for size, twice in ((4, 1), (2, 2), (2, 1), (1, 1)):                          # (the DOS program has each one twice)
            i = d.find(b''.join(bytes([c]) * twice + bytes(size - twice) for c in first))
            if i >= 0:
                return list(d[i:i + size * levels:size])
    raise SystemExit('no ceiling colours found in the .exe files of ' + DOS)


def palette(folder=None):
    """The game's 256 colours, from the player's own copy of the program."""
    head = bytes([0, 0, 0, 0, 0, 0xA8, 0, 0xA8, 0, 0, 0xA8, 0xA8])
    for scale in (1, 4):
        want = bytes(v // scale for v in head)
        for d in programs(folder):
            i = d.find(want)
            if i >= 0:
                return [tuple(min(255, v * scale) for v in d[i + 3 * k:i + 3 * k + 3]) for k in range(256)]
    raise SystemExit('no Wolfenstein palette found in the .exe files of ' + DOS)


def pars(folder=None):
    """The par times, out of the DOS program: "mm:ss" for each floor that has one (Spear of Destiny: for every floor)"""
    for d in programs(folder):
        if SPEAR:
            t = [s.decode().replace('?', '0') for s in re.findall(rb'(?:0\d:\d\d|\?\?:\?\?)(?=\0)', d)]
            for k in range(len(t) - 19):                    # (a program for both games has Wolfenstein 3D's first)
                if [t[k + 4], t[k + 9], t[k + 15], t[k + 17]] == ['00:00'] * 4 and '00:00' not in t[k:k + 4]:       # the boss floors
                    return t[k:k + 20] + ['00:00']
            continue
        t = re.findall(rb'0\d:\d\d(?=\0)', d)
        if len(t) >= 48:
            return [s.decode() for s in t]
    return None
