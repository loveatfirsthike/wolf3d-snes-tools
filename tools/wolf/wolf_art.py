"""The pictures of the walls, enemies and things, from the player's own copy of the DOS game (VSWAP), in their own colours.
With a DOOM2.WAD there, the walls and doors id Software shaded again for its secret levels come from that file.
Left out: the shadow that lies to the right of bosses and things (here it would turn with the view)."""
import collections
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'heretic')]
import heretic_art as H  # noqa: E402
import wolf_data as W  # noqa: E402

# enemies: Doom II's sprite name -> {frame: number of the DOS sprite}. The first four frames of the walkers have eight
# views: front, then clockwise; the last three are the mirrored second to fourth.
WALKERS = {
    'POSS': (58, 'E96 F98 G94 H90 I91 J92 K93 L95'),                          # guard
    'SPOS': (146, 'E185 F186 G178 H179 I180 J181 K183 L183'),                 # SS
    'CPOS': (246, 'E285 F286 G278 H279 I280 J281 K283 N284'),                 # officer
    'TROO': (195, 'E234 F235 G237 H227 I228 J229 K230 L232 M233'),            # mutant
    'SARG': (99, 'E99 F135 G136 H137 I131 K132 L133 N134')}                   # dog
OTHERS = {
    'BOS2': 'A296 B298 C296 D298 E300 F301 G302 H297 I304 K305 O303',         # Hans
    'SKEL': 'A307 B308 C309 D307 E308 F309 J311 K312 L310 M313 O315 Q316',    # Schabbs
    'HEAD': 'A321 B322 C323 D325 E321 F321 H329 J331 K332 L333',              # the fake Hitlers
    'CYBR': 'A334 B335 C336 D337 E338 F339 G334 I342 J343 K344 O341 P341',    # Hitler in his armour
    'SPID': 'A345 B346 C347 D345 E346 F347 G349 H350 I346 K354 M356 O358 S352',        # Hitler
    'SKUL': 'A289 B288 C289 D288 E288 F288 H0 I0',                            # ghost
    'BAL2': 'A326 B327 C382 D383 E384', 'FATB': 'A318', 'MISL': 'A370 B382 C383 D384'}       # the fake Hitlers' fire, a syringe, a rocket
if W.NOCTURNAL:
    OTHERS = {
        'BOS2': OTHERS['BOS2'], 'SKUL': OTHERS['SKUL'], 'MISL': OTHERS['MISL'], 'FATB': 'A370',      # Hans, ghost, explosion, rocket
        'HEAD': 'A0 B0 C0 D0 E0 F0 H0 J0 K0 L0', 'BAL2': 'A370 B382 C383 D384 E384',                  # nobody: wolf_back.py drops them
        'SKEL': 'A360 B361 C362 D360 E361 F362 J364 K365 L363 M366 O367 Q369',                       # Otto Giftmacher
        'CYBR': 'A396 B397 C398 D399 E401 F402 G396 I404 J405 K406 O407 P407',                       # General Fettgesicht
        'SPID': 'A385 B386 C387 D385 E386 F387 G389 H390 I385 K393 M394 O395 S392',                  # Gretel Grosse
        'XTRA': 'A402 B403 C361 D368'}                       # more pictures: Fettgesicht's gatling gun, Giftmacher walks and falls
if W.SPEAR:                                    # four more things: the enemies' pictures begin four later
    WALKERS = {n: (first + 4, ' '.join(f'{s[0]}{int(s[1:]) + 4}' for s in rest.split())) for n, (first, rest) in WALKERS.items()}
    OTHERS = {n: ' '.join(s[0] + '0' for s in rest.split()) for n, rest in OTHERS.items()}               # nobody: wolf_back.py drops them
    OTHERS.update({'BAL2': 'A292 B304 C305 D306 E306', 'FATB': 'A292', 'MISL': 'A292 B304 C305 D306'})    # a rocket, its explosion
    OTHERS.update({four: ' '.join(f'{chr(65 + k)}{n}' for k, n in enumerate(p)) for four, p in W.SPEAR_ART.values()})
MENU = (38, 39, 46, 56, 59, 63, 146, 152, 153, 154, 155, 156)     # the pause menu's own colours and its gun's greys (wolf_pause.py): they stay
SHADES = ((1, 1), (.72, .8), (.5, .5), (.33, .25))
CENTRED = ('BAL2', 'FATB', 'MISL', 'SPRK')
WALK = 8                                                                      # sprites from one step to the next
SHADOW_TOP, SHADOW_END, SHADOW_STEP = 57, (80, 104), 18                       # first row, the grey it begins with, change from dot to dot


def distance(a, b):
    """heretic_art.rgb_dist for every pair of two lists of colours"""
    a, b = a[:, None, :], b[None, :, :]
    rm, d = (a[..., 0] + b[..., 0]) / 2, (a - b) ** 2
    return np.sqrt((2 + rm / 256) * d[..., 0] + 4 * d[..., 1] + (2 + (255 - rm) / 256) * d[..., 2])


def names():
    """The enemies' sprite lumps, named as in Doom II"""
    out = [f'{four}{f}{v}' for four in WALKERS for f in 'ABCD' for v in range(1, 9)]
    out += [f'{four}{s[0]}{v}' for four, (_, rest) in WALKERS.items() for s in rest.split() for v in '01']
    pairs = {'SKELA': 'SKELA1D1', 'SKELC': 'SKELC1F1', 'BOS2A': 'BOS2A1C1', 'BOS2B': 'BOS2B1D1', 'MISLA': 'MISLA5'}
    for four, rest in OTHERS.items():
        for s in rest.split():
            n = four + s[0]
            out += [pairs[n]] if n in pairs else [n + '1', n + '0']
    return out


class Art:
    def __init__(self, palette, doom2=None):
        """palette: the 256 colours to draw in; doom2: H.Wad of DOOM2.WAD or None"""
        self.colours, self.wad = [tuple(c) for c in palette], doom2
        self.dos, self.vs, self.memo, self.asked = W.palette(), W.VSwap(), {}, collections.Counter()
        self.texs = H.textures(doom2) if doom2 else {}
        if doom2:
            self.doom = [tuple(doom2.by['PLAYPAL'][3 * i:3 * i + 3]) for i in range(256)]

    def tune(self, changes=90, spare=.7):
        """After everything was drawn once: the colours that are missed most take the places of those missed least. Each
        colour is also needed darker, for things further away."""
        want = collections.Counter()
        for c, n in self.asked.items():
            for k, share in SHADES:
                want[tuple(round(v * k) for v in c)] += n * share
        rgb = np.array(list(want), float)
        n = np.array(list(want.values()), float)
        cols = np.array(self.colours, float)
        ours = rgb[np.argsort(-n)[:700]]
        gone = {0, *MENU}
        for _ in range(changes):
            d = distance(rgb, cols)
            d[:, 0] = 1e9
            order = np.argsort(d, 1)[:, :2]
            at = np.arange(len(rgb))
            first, second = d[at, order[:, 0]], d[at, order[:, 1]]
            lost = np.bincount(order[:, 0], n * (second - first), 256)
            lost[list(gone)] = 1e18
            gain = (n[:, None] * np.maximum(0, first[:, None] - distance(rgb, ours))).sum(0)
            s, c = int(lost.argmin()), int(gain.argmax())
            if lost[s] > spare * gain[c] or gain[c] < 1:
                break
            cols[s] = ours[c]
            gone.add(s)
        self.colours = [tuple(int(v) for v in c) for c in cols]
        self.memo.clear()
        return len(gone) - 1 - len(MENU)

    def near(self, rgb):
        self.asked[rgb] += 1
        if rgb not in self.memo:
            self.memo[rgb] = min(range(1, 256), key=lambda k: H.rgb_dist(rgb, self.colours[k]))
        return self.memo[rgb]

    # ---- walls: {(x, y): colour}, 64 x 64
    def shaded(self, name):
        """A wall of Doom II's Wolfenstein levels: 128 x 128 for one tile, brought to half size"""
        rows = H.compose(self.wad, self.texs[name])
        out = {}
        for y in range(64):
            for x in range(64):
                four = [self.doom[max(rows[2 * y + j][2 * x + i], 0)] for i in (0, 1) for j in (0, 1)]
                out[x, y] = self.near(tuple(round(sum(c[k] for c in four) / 4) for k in range(3)))
        return out

    def plain(self, t, side=0):
        """A wall of the DOS game. Side 1 is drawn darker there; here both are equally bright."""
        rgb = {p: self.dos[c] for p, c in self.vs.wall(t, side).items()}
        light = lambda px: sum(map(sum, px.values()))  # noqa: E731
        gain = min(max(light({p: self.dos[c] for p, c in self.vs.wall(t).items()}) / light(rgb), 1), 1.8) if side else 1
        return {p: self.near(tuple(min(255, round(v * gain)) for v in c)) for p, c in rgb.items()}

    def walls(self):
        """-> {texture name: picture}"""
        out = {}
        for t, src in W.WALLS.items():
            if t not in W.SIGNS:
                out[f'WALL{t:02d}'] = self.shaded(src) if src in self.texs else self.plain(t)
            if t in W.TWO_SIDED:
                out[f'WALL{t:02d}E'] = self.plain(t, 1)
        # the engine shows a wall's last row now and then above its first one: on the view outside that was a line of grass
        # over the sky. In the ceiling's grey it is seen neither there nor on the floor.
        out['WALL16'].update({(x, 63): self.near(self.dos[0x1d]) for x in range(64)})
        for c in self.vs.wall(16).values():                       # seen in full daylight: its colours count more
            self.asked[self.dos[c]] += 4
        for name, (src, t) in W.DOORS.items():
            px = self.shaded(src) if src in self.texs else self.plain(t)
            if name == 'DOORR' and src not in self.texs:                      # the back of the door
                px = {(63 - x, y): c for (x, y), c in px.items()}
            out[name] = px
        return out

    # ---- sprites
    def solid(self, px, thing=False):
        """Without the shadow on the floor. In each of the last rows it begins light grey at the outer end and gets darker
        inwards, in small steps, sometimes with some black in its middle; there the thing itself begins. Scenery: a long
        black strip next to it goes as well (on an enemy it could be his clothes)."""
        def grey(p):
            c = self.dos[px[p]] if p in px else (0, 99, 0)
            return c[0] if max(c) - min(c) <= 8 else None
        gone = set()
        for y in range(SHADOW_TOP, 64):
            row = [x for x, q in px if q == y]
            for x, step in ((max(row), -1), (min(row), 1)) if row else ():
                v = grey((x, y))
                if v is None or not SHADOW_END[0] <= v <= SHADOW_END[1]:
                    continue
                while (x, y) in px:
                    n = grey((x, y))
                    if n is None or not v - SHADOW_STEP <= n <= v:
                        black = 0
                        while v < 60 and black < 13 and grey((x + black * step, y)) == 0:
                            black += 1
                        n = grey((x + black * step, y))
                        if not black or not (n is not None and 0 < n < 48 or thing and n is None and 6 <= black < 13):
                            break
                        if n is None:
                            gone |= {(x + k * step, y) for k in range(black)}
                            break
                        gone |= {(x + k * step, y) for k in range(black)}
                        x += black * step
                    gone.add((x, y))
                    x, v = x + step, n
            # a piece of shadow of its own, beside the thing: all of it, even where it gets lighter again
            left = sorted(x for x in row if (x, y) not in gone)
            while left:
                n = next((k for k in range(1, len(left)) if left[k] != left[k - 1] + 1), len(left))
                if all(48 <= (grey((x, y)) or 0) <= SHADOW_END[1] for x in left[:n]) and any((x, y) in gone for x in row):
                    gone |= {(x, y) for x in left[:n]}
                left = left[n:]
        return {p: c for p, c in px.items() if p not in gone}

    def sprite(self, number, shadow=False, thing=False):
        """DOS sprite -> {(x, y): colour} on its 64 x 64 field"""
        px = self.vs.sprite(self.vs.first + number)
        if not shadow:
            px = self.solid(px, thing)
        if thing:                                             # small, but looked at: its colours count more
            for c in px.values():
                self.asked[self.dos[c]] += 4
        return {p: self.near(self.dos[c]) for p, c in px.items()}

    def enemies(self, names):
        """-> {lump name: (picture, left, top)} for every sprite lump of Doom II's that an enemy of ours replaces"""
        out = {}
        for n in names:
            four, frame = n[:4], n[4:5]
            if four in WALKERS and n[5:6].isdigit():
                first, rest = WALKERS[four]
                table = dict((s[0], int(s[1:])) for s in rest.split())
                view = int(n[5])
                if frame in 'ABCD' and view:
                    k = first + WALK * 'ABCD'.index(frame) + (view - 1 if view <= 5 else 9 - view)
                    px = self.sprite(k, True)
                    if view > 5:
                        px = {(63 - x, y): c for (x, y), c in px.items()}
                elif frame in table:
                    px = self.sprite(table[frame], True)
                else:
                    continue
            elif four in OTHERS:
                table = dict((s[0], int(s[1:])) for s in OTHERS[four].split())
                if frame not in table:
                    continue
                px = self.sprite(table[frame], four in CENTRED) if table[frame] else {}
            else:
                continue
            if four in CENTRED:
                x0, y0 = min(x for x, _ in px), min(y for _, y in px)
                w, h = max(x for x, _ in px) - x0 + 1, max(y for _, y in px) - y0 + 1
                out[n] = {(x - x0, y - y0): c for (x, y), c in px.items()}, w, h, w // 2, h // 2
            else:
                out[n] = px, 64, 64, 32, 64
        return out

    def thing(self, code):
        """The picture of object `code` of the DOS maps"""
        return self.sprite(95 if code == 124 else 2 + code - 23, thing=True)


# ---- rooms: the DOS game's grey floor and the ceiling colour of each level, light by the lamps ----------------------
FLOOR = 0x19                                                                  # colour of every floor
LAMPS = (26, 27, 37, 63) if W.SPEAR else (26, 27, 37)
BRIGHT, SOME, NONE = 176, 168, 160      # many lamps, some, none


def flat_names(number):
    """Floor and ceiling of level `number`"""
    return 'WFLOOR', f'WCEIL{W.ceilings()[number - 1]:02X}'


def light(tiles, things, outside=False):
    """Sector light: full daylight where a wall shows the view outside, else by the lamps. The engine doubles a room's
    darkness towards the far end, so small steps are seen well."""
    lamps = sum(t in LAMPS for t in things)
    return 255 if outside else BRIGHT if lamps * 40 >= tiles else SOME if lamps * 100 >= tiles else NONE


def flats(art):
    """-> [(lump name, 64 x 64 of one colour)]"""
    used = W.ceilings() if W.SPEAR else W.ceilings()[30:] if W.NOCTURNAL else W.ceilings(30)
    two = {'WFLOOR': FLOOR, **{f'WCEIL{c:02X}': c for c in used}}
    for c in two.values():
        art.asked[art.dos[c]] += 200000                                       # large areas: tune() should hit them well
    return [(n, bytes([art.near(art.dos[c])]) * 4096) for n, c in two.items()]
