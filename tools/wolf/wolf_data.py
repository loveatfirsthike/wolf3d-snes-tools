"""Reads the player's own Wolfenstein 3D files: levels (MAPHEAD/GAMEMAPS), pictures (VSWAP), and the object table
that says what every object code of the original maps becomes on the SNES. No game data is stored in here."""
import os
import struct

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
SRC = os.environ.get('WOLF_SRC') or (ROOT if os.path.isdir(os.path.join(ROOT, 'WOLFENSTEIN')) else os.path.join(ROOT, '..'))
DOS = os.path.join(SRC, 'WOLFENSTEIN', 'DOS', 'Wolfenstein 3D')
TC = os.path.join(SRC, 'WOLFENSTEIN', 'original missions', 'original.wad')
DOOM2 = os.path.join(SRC, 'Doom II', 'DOOM2.WAD')
TITLE = os.environ.get('WOLF_TITLE') or os.path.join(SRC, 'WOLFENSTEIN', 'images', 'WOLF FXb.png')    # if it is there
WAD = os.path.join(ROOT, 'build', 'WOLF.WAD')
MAPS = [int(n) for n in os.environ.get('WOLF_FLOORS', '').split()] or [*range(1, 31)]     # floors on this cartridge, in slot order
SLOTS = [f'E{k // 9 + 1}M{k % 9 + 1}' for k in range(30)]   # the engine's level slots (the last three are ours: wolf_slots.py)
MARKERS = [f'MAP{41 + k}' for k in range(len(MAPS))]        # in our WAD; numbers that mean nothing to the Doom II tools
FIXED = 5000                               # thing number in our WAD = FIXED + object code of the original map
# Objects per level (rle.i): the engine's tables, and how many of them the levels may use at one skill. Doom-FX has
# 180 and 100. Measured in the busiest halls: no objects at all 11.1 frames a second, 172 of them 10.6, all of them
# 10.5, and all the guards of the hardest skill 10.4: the walls cost the time, only the 28 nearest objects are drawn.
MAX_FIXED = int(os.environ.get('WOLF_MAX_FIXED', 372))
MAX_MOVABLE = int(os.environ.get('WOLF_MAX_MOVABLE', 132))
FIXED_BUDGET = int(os.environ.get('WOLF_FIXED', MAX_FIXED - 8))
GUARD_BUDGET = int(os.environ.get('WOLF_GUARDS', MAX_MOVABLE - 20))     # 16 stay free for drops, plus the player

# ---- objects ------------------------------------------------------------------------------------------------
# code: (name, conversion's sprite or None = the original's own picture, kind)
# kind: 'solid' / 'open' (walk through) / 'hang' (at the ceiling, never solid) / 'item:<engine item slot>'
OBJECTS = {
    23: ('puddle', 'POB2A0', 'open'), 24: ('green barrel', 'BAR1A0', 'solid'),
    25: ('table and chairs', 'COL5A0', 'solid'), 26: ('floor lamp', 'CBRAA0', 'solid'),
    27: ('chandelier', 'COLUA0', 'hang'), 28: ('hanged man', 'HDB4A0', 'hang'),
    29: ('dog food', 'BON1A0', 'item:HealthBonus'), 30: ('pillar', 'ELECA0', 'solid'),
    31: ('tree', 'TRE2A0', 'solid'), 32: ('skeleton', 'BRS1A0', 'open'), 33: ('sink', 'HDB5A0', 'solid'),
    34: ('plant', 'SMITA0', 'solid'), 35: ('urn', 'POL2A0', 'solid'), 36: ('table', 'COL1A0', 'solid'),
    37: ('ceiling lamp', None, 'hang'), 38: ('hanging pans', 'HDB1A0', 'hang'), 39: ('armor', 'COL2A0', 'solid'),
    40: ('cage', 'GOR3A0', 'hang'), 41: ('cage with skeleton', 'HDB3A0', 'hang'), 42: ('bones', 'POB1A0', 'open'),
    43: ('gold key', 'YKEYA0', 'item:YellowKeyCard'), 44: ('silver key', 'BKEYA0', 'item:BlueKeyCard'),
    45: ('bed', 'POL3A0', 'solid'), 46: ('basket', 'TRE1A0', 'open'), 47: ('dinner', 'STIMA0', 'item:StimPak'),
    48: ('first aid', 'MEDIA0', 'item:Medikit'), 49: ('clip', 'CLIPA0', 'item:Clip'),
    50: ('machine gun', 'SHOTA0', 'item:RocketLauncher'), 51: ('gatling gun', 'MGUNA0', 'item:ChainGun'),
    52: ('cross', None, 'item:ArmorBonus'), 53: ('chalice', None, 'item:ArmorGreen'),
    54: ('chest', 'BON2A0', 'item:ArmorBlue'), 55: ('crown', None, 'item:BackPack'),
    56: ('one up', 'SOULA0', 'item:SoulSphere'), 57: ('gibs', 'GOR4A0', 'open'), 58: ('barrel', 'COL4A0', 'solid'),
    59: ('well', 'COL6A0', 'solid'), 60: ('dry well', 'CEYEA0', 'solid'), 61: ('blood', 'HDB6A0', 'open'),
    62: ('flag', 'POL4A0', 'solid'), 64: ('bones 2', 'SMRTA0', 'open'), 65: ('bones 3', 'SMBTA0', 'open'),
    66: ('bones 4', 'SMGTA0', 'open'), 67: ('hanging pots', 'HDB2A0', 'hang'), 68: ('stove', None, 'solid'),
    69: ('spears', 'GOR5A0', 'solid'), 70: ('vines', 'GOR1A0', 'open'), 124: ('dead guard', 'POSSL0', 'open')}
# 63 (the "Call Apogee" spot) is left out on purpose.
DECOR = [c for c in OBJECTS if not OBJECTS[c][2].startswith('item')]
ITEMS = {c: OBJECTS[c][2][5:] for c in OBJECTS if OBJECTS[c][2].startswith('item')}


def lump(code):
    """Our sprite lump for an object: WH.. hangs (keeps its empty lower part), WO.. stands on the floor."""
    return ('WH' if OBJECTS[code][2] == 'hang' else 'WO') + f'{code:03d}A'


# enemies: first code of the block present on every skill; +36 from normal on, +72 hard only
ENEMIES = [(108, 8, 3004), (116, 8, 65), (126, 8, 9), (134, 8, 3002)]     # guard, officer, SS, dog (standing, patrolling)
MUTANT = 216                                                               # +18 / +36
BOSSES = {214: 69, 196: 66, 178: 16, 160: 3005, 224: 3006, 225: 3006, 226: 3006, 227: 3006}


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


def facing(code):
    """The way an enemy looks at the start: 0 east, 90 north, 180 west, 270 south (bosses: 0)"""
    for adds, posts in (((0, 36, 72), [f for f, _, _ in ENEMIES]), ((0, 18, 36), [MUTANT])):
        for first in (f + a for a in adds for f in posts):
            if first <= code < first + 8:
                return (code - first) % 4 * 90
    return 0


# ---- walls: number in the original map -> texture. (conversion texture or None = the original's own picture)
# The look-alikes are one picture: grey stone 1 = 2 = 27, blue stone 8 = 9, mossy stone 24 = 26.
SAME = {2: 1, 27: 1, 9: 8, 26: 24}
WALLS = {1: 'BSTONE1', 3: 'BRICK3', 4: 'BRICK4', 5: None, 6: 'BRICK2', 7: None, 8: 'BRWINDOW', 10: 'BRONZE1',
         11: 'ZIMMER4', 12: 'ZIMMER3', 13: 'WOOD6', 14: ('BSTONE3', 'TANROCK3'), 15: 'CEMENT8', 16: None,
         17: 'CEMENT7', 18: 'MARBFAC4', 19: 'MODWALL2', 20: 'MARBGRAY', 21: ('SW2SKULL', 'WOOD8'), 22: None,
         23: 'BRICKLIT', 24: 'TANROCK4', 25: 'MODWALL3', 28: ('PANEL2', 'PANEL1')}       # (east/west, north/south faces)
DOORS = {'DOORL': 'STUCCO', 'DOORR': 'STUCCO1', 'DOORLIFT': 'WOOD7', 'DOORGOLD': 'WOOD9', 'DOORSILV': 'STUCCO3',
         'JAMB': 'STUCCO2'}


def wall_texture(t, ew):
    t = SAME.get(t, t)
    if t not in WALLS:
        t = 1
    return f'WALL{t:02d}' + ('E' if ew and isinstance(WALLS[t], tuple) else '')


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


def dos_map(number):
    """-> (name, width, height, walls, objects), both planes as flat lists"""
    h = open(os.path.join(DOS, 'MAPHEAD.WL6'), 'rb').read()
    g = open(os.path.join(DOS, 'GAMEMAPS.WL6'), 'rb').read()
    tag, = struct.unpack_from('<H', h)
    p = struct.unpack_from('<3i3H2H16s', g, struct.unpack_from('<i', h, 4 * number - 2)[0])
    planes = [_rlew(_carmack(g[p[k]:p[k] + p[3 + k]]), tag) for k in (0, 1)]
    if number == 18:
        _small_maze(*planes, p[6])
    if number == 27:
        _short_maze(*planes, p[6])
    return p[8].split(b'\0')[0].decode(), p[6], p[7], *planes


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
        d = open(os.path.join(DOS, 'VSWAP.WL6'), 'rb').read()
        n, self.first, sounds = struct.unpack_from('<3H', d)
        self.bj = sounds - 28                       # BJ running and jumping; behind him four weapons, 5 pictures each
        off = struct.unpack_from(f'<{n}I', d, 6)
        size = struct.unpack_from(f'<{n}H', d, 6 + 4 * n)
        self.page = lambda i: d[off[i]:off[i] + size[i]]

    def wall(self, t):
        b = self.page(2 * (t - 1))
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


def palette():
    """The game's 256 colours, from the player's own copy of the program."""
    head = bytes([0, 0, 0, 0, 0, 0xA8, 0, 0xA8, 0, 0, 0xA8, 0xA8])
    for scale in (1, 4):
        want = bytes(v // scale for v in head)
        for f in sorted(os.listdir(DOS)):
            if f.lower().endswith('.exe'):
                d = open(os.path.join(DOS, f), 'rb').read()
                i = d.find(want)
                if i >= 0:
                    return [tuple(min(255, v * scale) for v in d[i + 3 * k:i + 3 * k + 3]) for k in range(256)]
    raise SystemExit('no Wolfenstein palette found in the .exe files of ' + DOS)
