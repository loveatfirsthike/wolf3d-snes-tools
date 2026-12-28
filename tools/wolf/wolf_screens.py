"""Everything around the game: credits, title, menus, music test, floor tally and episode endings, from the pictures,
lettering and texts in the player's own copy of the DOS game (VGAGRAPH), laid out again for the SNES's 256 x 224.

Every screen is one 256 colour picture (Mode 3, BG1). What changes on it (menu lines, switches, numbers) is drawn in
16 colours on BG2 from ready-made pieces of map. Writes DATA/SCR/* and HD/source/wolfscr.i. Run after wolf_music.py."""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'heretic'), os.path.join(HERE, '..', 'amirun')]
import wolf_data as W  # noqa: E402
import wolf_hud as U  # noqa: E402
import wolf_logo  # noqa: E402

WIDE, HIGH = 256, 224
EPISODE = int(os.environ.get('D2_EPISODE', 1))
# DOS colours of the menus
BORDER, PANEL, DARK, EDGE, STRIPE, TEXT, HIGHLIGHT, READ, HEAD = 0x29, 0x2d, 0x2b, 0x23, 0x2c, 0x17, 0x13, 0x4a, 0x47
TEAL, PAPER = 0x7f, 0x11
SMALL, BIG = 1, 2                                   # the two fonts
P = {'gun': 11, 'off': 13, 'on': 14, 'options': 10, 'control': 26, 'face': 19, 'episode': 30, 'bj': 43, 'bj2': 84,
     'title': 87, 'credits': 89, 'psyched': 134, 'digit': 45, 'letter': 55, 'colon': 44, 'percent': 81}


class Art(U.Vga):
    def __init__(self):
        super().__init__()
        self.pal = [tuple(c) for c in W.palette()]
        self.fonts = {n: self.chunk(n) for n in (SMALL, BIG)}

    def glyph(self, font, c):
        f = self.fonts[font]
        h, at, w = struct.unpack_from('<h', f)[0], struct.unpack_from('<H', f, 2 + 2 * ord(c))[0], f[514 + ord(c)]
        return [f[at + y * w:at + (y + 1) * w] for y in range(h)]

    def width(self, font, s):
        return sum(self.fonts[font][514 + ord(c)] for c in s)


class Canvas:
    """DOS colour numbers; None = see-through"""
    def __init__(self, art, colour=0, w=WIDE, h=HIGH):
        self.art, self.w, self.h = art, w, h
        self.px = [[colour] * w for _ in range(h)]

    def box(self, x, y, w, h, c):
        for yy in range(max(0, y), min(self.h, y + h)):
            for xx in range(max(0, x), min(self.w, x + w)):
                self.px[yy][xx] = c

    def pic(self, n, x, y, part=None, clear=None):
        p = self.art.pic(n)
        x0, y0, x1, y1 = part or (0, 0, len(p[0]), len(p))
        for yy in range(y0, y1):
            for xx in range(x0, x1):
                c = p[yy][xx]
                X, Y = x + xx - x0, y + yy - y0
                if c != clear and 0 <= X < self.w and 0 <= Y < self.h:
                    self.px[Y][X] = c

    def text(self, s, x, y, c, font=BIG, centre=False):
        if centre:
            x -= self.art.width(font, s) // 2
        for ch in s:
            g = self.art.glyph(font, ch)
            for yy, row in enumerate(g):
                for xx, v in enumerate(row):
                    if v and 0 <= x + xx < self.w and 0 <= y + yy < self.h:
                        self.px[y + yy][x + xx] = c
            x += len(g[0])
        return x

    def window(self, x, y, w, h):
        self.box(x, y, w, h, PANEL)
        self.box(x, y, w, 1, EDGE), self.box(x, y, 1, h, EDGE)
        self.box(x, y + h - 1, w, 1, DARK), self.box(x + w - 1, y, 1, h, DARK)
        # the light comes from below right in the original
        self.box(x, y + h - 1, w, 1, EDGE), self.box(x + w - 1, y, 1, h, EDGE)
        self.box(x, y, w, 1, DARK), self.box(x, y, 1, h, DARK)

    def rgb(self):
        return [[self.art.pal[c or 0] for c in r] for r in self.px]


def scaled(art, n):
    """A whole DOS screen at 256 x 224: both fill a television's picture, so nothing gets out of shape."""
    from PIL import Image
    p = art.pic(n)
    im = Image.new('RGB', (len(p[0]), len(p)))
    im.putdata([art.pal[c] for r in p for c in r])
    im = im.resize((WIDE, HIGH), Image.LANCZOS)
    d = list(im.getdata())
    return [d[y * WIDE:(y + 1) * WIDE] for y in range(HIGH)]


# small letters, 6 high, for the lines under an own title picture
PIXELS = {k: v.split() for k, v in {
    'A': '.##. #..# #..# #### #..# #..#', 'B': '###. #..# ###. #..# #..# ###.', 'C': '.### #... #... #... #... .###',
    'D': '###. #..# #..# #..# #..# ###.', 'E': '#### #... ###. #... #... ####', 'F': '#### #... ###. #... #... #...',
    'H': '#..# #..# #### #..# #..# #..#', 'I': '# # # # # #', 'J': '..# ..# ..# ..# #.# .#.',
    'L': '#.. #.. #.. #.. #.. ###', 'M': '#...# ##.## #.#.# #...# #...# #...#', 'N': '#..# ##.# ##.# #.## #.## #..#',
    'O': '.##. #..# #..# #..# #..# .##.', 'P': '###. #..# #..# ###. #... #...', 'R': '###. #..# #..# ###. #.#. #..#',
    'S': '.### #... .##. ...# ...# ###.', 'T': '### .#. .#. .#. .#. .#.', 'U': '#..# #..# #..# #..# #..# .##.',
    'W': '#...# #...# #...# #.#.# ##.## #...#', 'X': '#..# #..# .##. .##. #..# #..#', 'Y': '#.# #.# #.# .#. .#. .#.',
    '3': '###. ...# .##. ...# ...# ###.', ',': '.. .. .. .. .# #.', '.': '. . . . . #', "'": '# # . . . .',
    '-': '... ... ... ### ... ...', ' ': '.. .. .. .. .. ..'}.items()}


def pixel_text(px, s, y, colour, x=None, right=None):
    """-> x after the last letter"""
    if x is None:
        x = right - sum(len(PIXELS[c][0]) + 1 for c in s) + 1
    for c in s:
        for j, row in enumerate(PIXELS[c]):
            for i, v in enumerate(row):
                if v == '#':
                    px[y + j][x + i] = colour
        x += len(PIXELS[c][0]) + 1
    return x


def title(art):
    """Your own picture (W.TITLE) if there is one, else the DOS game's title from the player's VGAGRAPH: "FX" takes the place
    of "3-D", and our two lines go under id's. All small letters are drawn dot by dot: they would only blur when a
    big picture is made smaller."""
    if os.path.isfile(W.TITLE):
        return own_title()
    from PIL import Image
    red, ceiling, floor, screen = (168, 0, 0), 0x1d, 0x19, P['title']
    p = [list(r) for r in art.pic(screen)]
    logo, (x0, y0, x1, y1) = [r[227:300] for r in p[167:186]], (195, 51, 290, 93)
    for y in range(167, 186):
        p[y][227:300] = [floor] * 73
    for y in range(y0, y1 + 4):                             # "3-D", but not the letters above it or the lamp
        x2 = x1 if y < y1 else 230
        p[y][x0:x2] = [ceiling] * (x2 - x0)
    im = Image.new('RGB', (len(p[0]), len(p)))
    im.putdata([art.pal[c] for r in p for c in r])
    d = list(im.resize((WIDE, HIGH), Image.LANCZOS).getdata())
    px = [d[y * WIDE:(y + 1) * WIDE] for y in range(HIGH)]
    for j, (row, edge) in enumerate(zip(wolf_logo.SHAPE, wolf_logo.EDGE)):
        for i, (c, e) in enumerate(zip(row, edge)):
            if c != '.':
                x, y, v, e = wolf_logo.AT[0] + i, wolf_logo.AT[1] + j, wolf_logo.COLOURS[c], int(e)
                px[y][x] = tuple(round(((v >> s & 255) * e + b * (9 - e)) / 9) for s, b in zip((16, 8, 0), px[y][x]))
    for j, row in enumerate(logo):                         # id's lines in their own size
        px[178 + j][248 - 73:248] = [art.pal[c] for c in row]
    pixel_text(px, 'CHANNEL 3 LABS, JEREMYSART.', 202, red, right=248)
    pixel_text(px, "BUILT WITH RANDY LINDEN'S DOOM-FX", 211, red, right=248)
    return px


def own_title():
    """W.TITLE with its lines at the bottom drawn again"""
    from PIL import Image
    im = Image.open(W.TITLE).convert('RGB').resize((WIDE, HIGH), Image.LANCZOS)
    d = list(im.getdata())
    px = [d[y * WIDE:(y + 1) * WIDE] for y in range(HIGH)]
    logo = [r[180:198] for r in px[188:205]]
    for y in range(184, HIGH):                      # the floor without the lines
        px[y][128:] = [px[y][120]] * (WIDE - 128)
    red, x, y = (168, 0, 0), 248 - 17 - 64, 181
    for j, row in enumerate(logo):
        px[y + j][x:x + 18] = row
    pixel_text(px, 'AN', y + 2, red, right=x - 3)
    pixel_text(px, 'SOFTWARE, INC.', y + 2, red, x=x + 21)
    pixel_text(px, 'PRODUCTION', y + 10, red, x=x + 21)
    pixel_text(px, 'CHANNEL 3 LABS, JEREMYSART.', y + 21, red, right=248)
    pixel_text(px, "BUILT WITH RANDY LINDEN'S DOOM-FX", y + 30, red, right=248)
    return px


def credits(art):
    """The credits are 320 wide: each block of names is cut out whole and the blocks move together."""
    p = art.pic(P['credits'])
    red, line = p[60][2], 162
    c = Canvas(art, red)
    for y in range(17, 45):                         # the black band behind the logo
        c.box(0, y + 1, WIDE, 1, p[y][60])
    c.box(0, 186, WIDE, 1, p[line][30])
    # (block in the DOS picture) -> centre x, y
    for box, x, y in (((131, 14, 190, 68), 128, 15), ((9, 75, 103, 107), 62, 74), ((204, 75, 313, 96), 190, 74),
                      ((130, 75, 190, 107), 128, 112), ((55, 122, 130, 142), 62, 154), ((175, 122, 284, 142), 184, 154),
                      ((144, 158, 173, 167), 128, 182), ((72, 179, 143, 195), 62, 200), ((164, 172, 255, 195), 184, 193)):
        c.box(x - (box[2] - box[0]) // 2 - 2, y, box[2] - box[0] + 4, box[3] - box[1], red) if y == 182 else None
        c.pic(P['credits'], x - (box[2] - box[0]) // 2, y, box)
    return c


def backdrop(art, head=None, footer=True):
    c = Canvas(art, BORDER)
    if head:
        c.box(0, 18, WIDE, 24, 0), c.box(0, 40, WIDE, 1, STRIPE)
        w = art.size[P[head] - 3][0]
        c.pic(P[head], (WIDE - w) // 2, 8)
    if footer:
        x = c.text('A', 78, 206, TEXT, SMALL)
        x = c.text(' SELECT   ', x, 206, EDGE, SMALL)
        x = c.text('B', x, 206, TEXT, SMALL)
        c.text(' BACK', x, 206, EDGE, SMALL)
    return c


# the letters of "Sound" on the DOS game's plaques: (plaque, x from, x to, y from, y to, up or down)
SOUND = [(90, 109, 129, 12, 45, -2), (26, 47, 62, 10, 42, 0), (27, 31, 47, 18, 41, 0), (26, 62, 79, 18, 42, 0),
         (28, 88, 110, 10, 42, -1)]


def sound_plaque(art, c, y=8):
    c.box(0, y + 10, WIDE, 24, 0), c.box(0, y + 32, WIDE, 1, STRIPE)
    x = (WIDE - 152) // 2
    c.pic(P['options'], x, y)
    c.box(x + 14, y + 8, 128, 36, 0)
    x = (WIDE - sum(b - a for _, a, b, _, _, _ in SOUND)) // 2
    for n, a, b, top, end, move in SOUND:
        c.pic(n, x, y + top + move, (a, top, b, end), clear=0)
        x += b - a


READ_THIS = (3, 5, 11)                              # its story and its hints; the rest is about ordering
MAIN = ['New Game', 'Sound', 'Sharp View', 'Control', 'Read This!', 'Back to Title']
NAMES = ['Escape from Wolfenstein', 'Operation: Eisenfaust', 'Die, Fuhrer, Die!']
SKILLS = ['Can I play, Daddy?', "Don't hurt me.", "Bring 'em on!", 'I am Death incarnate!']


FRAME_TOP, FRAME_LEFT, FRAME_RIGHT, FRAME_END = 6, 7, 8, 9


def paper(art, number, of):
    """An empty page in the original's stone frame"""
    c = Canvas(art, PAPER)
    c.pic(FRAME_TOP, 0, 0)
    for y in (8, HIGH - 24 - 192):
        c.pic(FRAME_LEFT, 0, y), c.pic(FRAME_RIGHT, WIDE - 8, y)
    c.pic(FRAME_END, 0, HIGH - 24, (116, 0, 190, 24)), c.pic(FRAME_END, 74, HIGH - 24, (122, 0, 304, 24))
    c.text(f'pg {number} of {of}', 74 + 68 + 46, HIGH - 24 + 7, 0x4f, SMALL, True)
    return c


def flow(art, text, pages=None, without=()):
    """The DOS game's own page layout (^ codes) for our width: words wrap around the pictures. A paragraph with one of
    the words in `without` is left out. -> [Canvas]"""
    text = text.replace('\r', '').split('^P')[1:]
    text = [text[i - 1] for i in pages] if pages else text
    for i, page in enumerate(text):                 # a page with nothing but its heading left goes too
        kept = [s for s in page.split('\n')[1:] if not any(w in s for w in without)]
        if without and not any(len(s) > 60 for s in kept):
            text[i] = None
    text = [page for page in text if page]
    out, step, top = [], 10, 14
    for number, page in enumerate(text):
        c = paper(art, number + 1, len(text))
        rows = (HIGH - 26 - top) // step
        left, right = [14] * 60, [WIDE - 12] * 60
        colour, row = 0, 0
        fresh, empty = True, False
        for line in page.split('\n')[1:]:
            line = line.split('^;')[0].rstrip()
            if line.startswith('^E'):
                break
            if any(w in line for w in without):
                continue
            pic = line.startswith('^G')
            if pic:
                a, b, n = (int(v) for v in line[2:].split(',')[:3])
                if n in (3, 4, 5):                  # the others are not in this version of the DOS game
                    w, h = art.size[n - 3]
                    px, py = (12 if b < 160 else WIDE - 12 - w), max(a, 14)
                    c.pic(n, px, py)
                    for r in range(rows):
                        if top + r * step + step > py - 1 and top + r * step < py + h + 2:
                            (left if px < 100 else right)[r] = px + w + 4 if px < 100 else px - 4
                continue
            x = None
            words = line.split()
            if not words and (fresh or empty):                 # no empty lines at the top: they made room for a picture
                continue
            empty = not words
            for w in words:
                shown = w
                while '^' in shown:
                    k = shown.index('^')
                    code = shown[k + 1].upper()
                    if code == 'C':
                        colour, shown = int(shown[k + 2:k + 4], 16), shown[:k] + shown[k + 4:]
                    elif code == '>':
                        x, shown = WIDE // 2, shown[:k] + shown[k + 2:]
                    else:
                        raise SystemExit(f'unknown page code ^{code}')
                if not shown:
                    continue
                fresh = False
                if x is None:
                    x = left[row]
                if x + art.width(SMALL, shown) > right[row]:
                    row += 1
                    x = left[row]
                if row >= rows:
                    raise SystemExit(f'page {number + 1} does not fit: {shown}')
                x = c.text(shown, x, top + row * step, colour, SMALL)
                if not shown.endswith('-') or shown.endswith('--'):
                    x += art.width(SMALL, ' ')
            if x is not None or not words:
                row += 1
        out.append(c)
    return out


# what the DOS game's song codes stand for
SONGS = {'NAZI_NOR': 'Title', 'ENDLEVEL': 'End of Level', 'GETTHEM': 'Get Them Before They Get You',
         'SEARCHN': 'Searching for the Enemy', 'POW': 'P.O.W.', 'SUSPENSE': 'Suspense', 'WARMARCH': 'The March to War',
         'CORNER': 'Enemy Around the Corner', 'NAZI_OMI': 'The Nazi Anthem', 'PREGNANT': 'Lurking...',
         'GOINGAFT': 'Going After Hitler', 'HEADACHE': 'Pounding Headache', 'DUNGEON': 'Into the Dungeons',
         'INTROCW3': 'Kill the S.O.B.', 'NAZI_RAP': 'The Nazi Rap', 'TWELFTH': 'Twelfth Hour', 'ZEROHOUR': 'Zero Hour',
         'ULTIMATE': 'Ultimate Conquest', 'PACMAN': 'Wolf Pac', 'WONDERIN': 'Wondering About My Loved Ones',
         'ROSTER': 'Roster', 'URAHERO': "You're a Hero"}
CONTROLS = [('D-Pad', 'Move and turn'), ('Y', 'Fire'), ('A', 'Open doors, push walls'), ('B', 'Run'),
            ('X', 'Next weapon'), ('L  R', 'Step sideways'), ('Select', 'Map'), ('Start', 'Menu')]
TEXT_COLOURS = 48                                   # colours 0-47 belong to BG2 (three palettes), the rest to the picture
STEPS = 16                                          # of the loading bar
BLANK = 10                                          # a digit that is not there


class Layer:
    """BG2: pieces of map made of 16 colour tiles. Palettes 0 and 1 are the same but for colour 1, the lettering (dark /
    bright), so a line is there only once; 2 is free for pictures."""
    def __init__(self, art, normal=TEXT, bright=HIGHLIGHT):
        self.art, self.tiles, self.data = art, {bytes(64): 0}, bytearray()
        self.pal = [[0, normal], [0, bright], [0]]

    def piece(self, canvas, pick, first=None):
        """canvas: colour numbers, None = see-through. pick(tile column, row) -> palette. -> map words"""
        out = []
        for ty in range(canvas.h // 8):
            for tx in range(canvas.w // 8):
                k, cell = pick(tx, ty), bytearray()
                pal = self.pal[k]
                for y in range(8):
                    for x in range(8):
                        c = canvas.px[ty * 8 + y][tx * 8 + x]
                        if c is None:
                            cell.append(0)
                            continue
                        if c == 'text':
                            cell.append(1)
                            continue
                        if c not in pal[2 if k < 2 else 1:]:
                            for q in (self.pal[:2] if k < 2 else [pal]):
                                q.append(c)
                            assert len(pal) <= 16, 'too many colours in the lines of a menu'
                        cell.append(pal.index(c, 2 if k < 2 else 1))
                n = self.tiles.setdefault(bytes(cell), len(self.tiles))
                out.append(0x2000 | k << 10 | n if n else 0)
        return out

    def add(self, words):
        at = len(self.data)
        self.data += struct.pack(f'<{len(words)}H', *words)
        return at


def planar(cell, bits):
    out = bytearray()
    for b in range(0, bits, 2):
        for y in range(8):
            for k in (b, b + 1):
                out.append(sum((cell[y * 8 + x] >> k & 1) << 7 - x for x in range(8)))
    return bytes(out)


class Screen:
    """One picture and what changes on it. elements: (kind, x, y, w, h, data offset, bytes per variant, value)
    kind 0: variant = the chosen line; n: (value * 2 +) 1 if line n is chosen; 256: variant = value"""
    def __init__(self, picture, lines=0, layer=None):
        self.picture, self.lines, self.layer, self.elements = picture, lines, layer, []

    def element(self, kind, x, y, variants, value='0'):
        assert len({(c.w, c.h) for c, _ in variants}) == 1 and x % 8 == y % 8 == 0
        maps = [self.layer.piece(c, pick) for c, pick in variants]
        at = self.layer.add([n for m in maps for n in m])
        c = variants[0][0]
        self.elements.append((kind, x // 8, y // 8, c.w // 8, c.h // 8, at, len(maps[0]) * 2, value))

    def digits(self, places, variants):
        """The same ten digits (and a blank) at many places, each with its own number in ScrNum"""
        maps = [self.layer.piece(c, pick) for c, pick in variants]
        at = self.layer.add([n for m in maps for n in m])
        for i, (x, y) in enumerate(places):
            assert x % 8 == y % 8 == 0, (x, y)
            self.elements.append((256, x // 8, y // 8, 2, 2, at, 8, f'ScrNum+{2 * i}'))


def fewer(art, canvases, most=15):
    """No more than `most` colours in these pictures together: the closest and rarest pairs become one."""
    import collections
    use = collections.Counter(c for k in canvases for r in k.px for c in r if c is not None)
    become = {c: c for c in use}
    while len(use) > most:
        a, b = min(((a, b) for a in use for b in use if use[a] < use[b] or use[a] == use[b] and a < b),
                   key=lambda k: min(use[k[0]], 400) * sum((p - q) ** 2 for p, q in zip(art.pal[k[0]], art.pal[k[1]])))
        use[b] += use.pop(a)
        become = {c: b if d == a else d for c, d in become.items()}
    for k in canvases:
        k.px = [[become.get(c) for c in r] for r in k.px]
    return canvases


def line(art, w, h, draw):
    c = Canvas(art, None, w, h)
    draw(c)
    return c


def menu_line(art, s, n, y, words, x=80, gun=48, light=None, value='0', w=WIDE):
    """A line of a menu: dark, or bright with the gun in front; light: x of its switch"""
    out = []
    lights = fewer(art, [line(art, 24, 8, lambda c, i=i: c.pic(P[i], 0, 0)) for i in ('off', 'on')]) if light else ()
    for on in ((0, 1) if light else (0,)):
        for chosen in (0, 1):
            c = Canvas(art, None, w, 16 * len(words))
            for k, (text, font) in enumerate(words):
                c.text(text, x, 16 * k + (1 if font == BIG else 0), 'text', font)
            if chosen and gun is not None:
                c.pic(P['gun'], gun, 0, clear=BORDER)
            if light:
                for yy, r in enumerate(lights[on].px):
                    c.px[4 + yy][light:light + 24] = r
            out.append((c, lambda tx, ty, chosen=chosen: 2 if light and light // 8 <= tx < light // 8 + 3 else chosen))
    s.element(n + 1, 0, y, out, value)


def lettering(art, c, s, x, y, w=16):
    """The big letters of the tally screen, a little narrower if w < 16"""
    from PIL import Image
    for ch in s:
        n = {':': 44, '%': 55, '!': 82, "'": 83}.get(ch) or (45 + int(ch) if ch.isdigit() else 56 + ord(ch) - 65)
        if ch != ' ':
            p = art.pic(n)
            im = Image.new('RGB', (len(p[0]), len(p)))
            im.putdata([art.pal[v] for r in p for v in r])
            im = im.resize((w * len(p[0]) // 16, 16), Image.LANCZOS) if w != 16 else im
            for yy in range(im.size[1]):
                for xx in range(im.size[0]):
                    c.px[y + yy][x + xx] = im.getpixel((xx, yy))
            x += im.size[0]
        else:
            x += w
    return x


def screens(art):
    out = {'Credits': Screen(credits(art).rgb()), 'Title': Screen(title(art))}
    c = Canvas(art, 0x82)
    c.pic(88, WIDE - 88 - 16, HIGH - 64 - 24)
    out['Rated'] = Screen(c.rgb())

    c = backdrop(art, 'options')
    c.window(40, 58, 176, 108)
    s = out['Main'] = Screen(c.rgb(), len(MAIN), Layer(art))
    for i, words in enumerate(MAIN):
        sharp = words == 'Sharp View'
        menu_line(art, s, i, 64 + 16 * i, [(words, BIG)], light=184 if sharp else None, value='_SharpOn' if sharp else '0')

    c = backdrop(art)
    c.text('Which episode to play?', 128, 16, READ, BIG, True)
    c.window(6, 40, 244, 136)
    for i in range(3):
        c.pic(P['episode'] + i, 14, 52 + 40 * i)
    s = out['Episode'] = Screen(c.rgb(), 3, Layer(art))
    for i, name in enumerate(NAMES):
        menu_line(art, s, i, 48 + 40 * i, [(f'Episode {i + 1}', BIG), (name, SMALL)], 70, None)

    c = backdrop(art)
    c.text('How tough are you?', 128, 32, READ, BIG, True)
    c.window(6, 58, 244, 76)
    s = out['Skill'] = Screen(c.rgb(), 4, Layer(art))
    for i, words in enumerate(SKILLS):
        menu_line(art, s, i, 64 + 16 * i, [(words, BIG)], 38, 10)
    faces = fewer(art, [line(art, 24, 32, lambda c, i=i: c.pic(P['face'] + i, 0, 0)) for i in range(4)])
    s.element(0, 112, 152, [(c, lambda x, y: 2) for c in faces])

    c = backdrop(art, footer=False)
    x = c.text('A', 44, 206, TEXT, SMALL)
    x = c.text(' CHANGE   ', x, 206, EDGE, SMALL)
    x = c.text('B', x, 206, TEXT, SMALL)
    x = c.text(' BACK   ', x, 206, EDGE, SMALL)
    x = c.text('< >', x, 206, TEXT, SMALL)
    c.text(' SONG', x, 206, EDGE, SMALL)
    sound_plaque(art, c)
    c.window(6, 58, 244, 116)
    s = out['Sound'] = Screen(c.rgb(), 3, Layer(art))
    menu_line(art, s, 0, 72, [('Music', BIG)], 84, 14, 48, '_MusicOn')
    menu_line(art, s, 1, 96, [('Sound Effects', BIG)], 84, 14, 48, '_SoundsOn')
    menu_line(art, s, 2, 128, [('Music Test', BIG)], 84, 14)
    import wolf_music as M
    names = [SONGS.get(n, n) for n in M.ORDER]
    s.element(256, 0, 152, [(line(art, WIDE, 16, lambda c, n=n: c.text(n, WIDE // 2, 0, 'text', SMALL, True)),
                             lambda x, y: 0) for n in names], 'ScrSong')

    c = backdrop(art, 'control', False)
    x = c.text('B', 104, 206, TEXT, SMALL)
    c.text(' BACK', x, 206, EDGE, SMALL)
    c.window(6, 58, 244, 140)
    for i, (button, what) in enumerate(CONTROLS):
        c.text(button, 18, 64 + 16 * i, HIGHLIGHT, BIG), c.text(what, 90, 66 + 16 * i, TEXT, SMALL)
    out['Control'] = Screen(c.rgb())

    c = Canvas(art, TEAL)
    c.pic(P['bj'], 8, 16, (20, 0, 104, 88))
    c.px = c.rgb()
    lettering(art, c, 'FLOOR', 104, 16), lettering(art, c, 'COMPLETED', 104, 32)
    lettering(art, c, 'BONUS', 104, 56)
    lettering(art, c, 'TIME', 64, 104), lettering(art, c, ':', 172, 104)
    lettering(art, c, 'PAR', 80, 128), lettering(art, c, ':', 172, 128)
    for i, words in enumerate(('KILL RATIO', 'SECRET RATIO', 'TREASURE RATIO')):
        lettering(art, c, words, 174 - 11 * len(words), 152 + 24 * i, 11), lettering(art, c, '%', 232, 152 + 24 * i)
    out['Tally'] = s = Screen(c.px, 0, Layer(art))
    # the numbers: ScrNum+0 floor (2 digits), +4 bonus (6), +16 minutes, +20 seconds, +24 par, +32 three ratios (3 each)
    digits = [(line(art, 16, 16, lambda c, i=i: c.pic(45 + i, 0, 0)), lambda x, y: 2) for i in range(10)]
    digits.append((Canvas(art, None, 16, 16), lambda x, y: 2))
    at = [(200, 16), (216, 16)] + [(152 + 16 * i, 72) for i in range(6)] + \
         [(x, y) for y in (104, 128) for x in (136, 152, 184, 200)] + \
         [(184 + 16 * i, 152 + 24 * r) for r in range(3) for i in range(3)]
    s.digits(at, digits)

    c = Canvas(art, TEAL)
    c.pic(P['psyched'], 16, 88)
    c.box(16, 136, 224, 4, 0)
    s = out['Psyched'] = Screen(c.rgb(), 0, Layer(art))
    bars = []
    for i in range(STEPS + 1):
        c = Canvas(art, None, 224, 8)
        c.box(1, 1, 222 * i // STEPS, 2, 0x37)
        bars.append((c, lambda x, y: 2))
    s.element(0, 16, 136, bars)

    for n, page in enumerate(flow(art, art.chunk(138).decode('latin-1'), READ_THIS)):
        out[f'Read{n + 1}'] = Screen(page.rgb())
    for ep in range(3):
        for n, page in enumerate(flow(art, art.chunk(143 + ep).decode('latin-1'), without=('Nocturnal',))):
            out[f'End{ep + 1}{n + 1}'] = Screen(page.rgb())
    return out


def shown(art, s, chosen=0, values=()):
    """A screen with its changing parts, for the preview"""
    px, values = [r[:] for r in s.picture], list(values)
    for kind, x, y, w, h, at, stride, value in s.elements:
        v = chosen if kind == 0 else (values.pop(0) if values else 0) if kind == 256 else \
            (kind - 1 == chosen) + (2 if value != '0' else 0)
        for i, m in enumerate(struct.unpack_from(f'<{w * h}H', s.layer.data, at + v * stride)):
            cell = list(s.layer.tiles)[m & 1023]
            for q, c in enumerate(cell):
                if c:
                    px[(y + i // w) * 8 + q // 8][(x + i % w) * 8 + q % 8] = art.pal[s.layer.pal[m >> 10 & 7][c]]
    return px


def preview(shown, path, cols=4):
    from PIL import Image
    sheet = Image.new('RGB', (cols * 260, -(-len(shown) // cols) * 228))
    for i, px in enumerate(shown.values()):
        im = Image.new('RGB', (WIDE, HIGH))
        im.putdata([c for r in px for c in r])
        sheet.paste(im, (i % cols * 260, i // cols * 228))
    sheet.save(path)


# ---- for the SNES ----
SCR = os.path.join(U.FX, 'HD2/REALITY2/DATA/SCR')
PART = 0x3000                                       # bytes of tiles per packed file
BG2_TILES, BG2_MAP, BG1_MAP = 0x5000, 0x7800, 0x7c00


def bgr(c):
    return (c[0] >> 3) | (c[1] >> 3) << 5 | (c[2] >> 3) << 10


def pack(art, name, s):
    """-> {file part: data} and the list of transfers [(file, VRAM word address or None for the colours)]"""
    from PIL import Image
    im = Image.new('RGB', (WIDE, HIGH))
    im.putdata([c for r in s.picture for c in r])
    first = TEXT_COLOURS if s.layer else 1
    q = im.quantize(256 - first, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    colours = im.getcolors(256 - first)
    if colours:                                     # few enough: exactly the DOS game's
        order = [c for _, c in sorted(colours, key=lambda k: (-k[0], k[1]))]
        index = {c: i for i, c in enumerate(order)}
        px = [[index[c] for c in r] for r in s.picture]
    else:
        flat = (q.getpalette() + [0] * 768)[:768]
        order = [tuple(flat[i * 3:i * 3 + 3]) for i in range(256 - first)]
        d = q.tobytes()
        px = [d[y * WIDE:(y + 1) * WIDE] for y in range(HIGH)]
    pal = [0] * 256
    for i, c in enumerate(order):
        pal[first + i] = bgr(c)
    tiles, words = {}, []
    for ty in range(HIGH // 8):
        for tx in range(WIDE // 8):
            cell = bytes(px[ty * 8 + y][tx * 8 + x] + first for y in range(8) for x in range(8))
            words.append(tiles.setdefault(cell, len(tiles)))
    words += [words[-1]] * (1024 - len(words))
    chars = b''.join(planar(c, 8) for c in tiles)
    assert len(chars) <= 2 * (BG2_TILES if s.layer else BG2_MAP), f'{name}: {len(tiles)} different tiles'
    files, to = {}, []
    for i in range(0, len(chars), PART):
        files[f'T{i // PART}'] = chars[i:i + PART]
        to.append((f'T{i // PART}', i // 2))
    files['M'] = struct.pack('<1024H', *words)
    to.append(('M', BG1_MAP))
    if s.layer:
        for k, p in enumerate(s.layer.pal):
            for i, c in enumerate(p[1:]):
                pal[16 * k + 1 + i] = bgr(art.pal[c])
        chars = b''.join(planar(c, 4) for c in s.layer.tiles)
        assert len(chars) <= 2 * (BG2_MAP - BG2_TILES), f'{name}: too much lettering'
        files['L'] = chars
        to.append(('L', BG2_TILES))
    files['P'] = struct.pack('<256H', *pal)
    to.append(('P', None))
    return files, to


def write(art, made):
    import concurrent.futures
    import amiga
    os.makedirs(SCR, exist_ok=True)
    m = amiga.Amiga(U.FX, os.path.join(W.ROOT, 'build', 'wolf_screens.log'))
    out, data, size, jobs = [], [], 0, []
    out.append(';\n;\tTHE SCREENS: made by wolf_screens.py\n;\n')
    for i, name in enumerate(made):
        out.append(f'sid{name}\t\tequ\t{i}\n')
    ends = [sum(k.startswith(f'End{ep + 1}') for k in made) for ep in range(3)]
    out.append(f'sidReads\t\tequ\t{sum(k.startswith("Read") for k in made)}\n')
    out.append('ScrTable\n' + ''.join(f'\tdc.w\t<(X{n}),<(E{n}),{s.lines},{3 if s.layer else 1}\n' for n, s in made.items()))
    out.append('ScrEnds\n' + ''.join(f'\tdc.w\tsidEnd{ep + 1}1,{ends[ep]}\n' for ep in range(3)))
    for name, s in made.items():
        files, to = pack(art, name, s)
        out.append(f'X{name}\n')
        for part, at in to:
            path = os.path.join(SCR, f'{name}.{part}')
            old = open(path, 'rb').read() if os.path.exists(path) else None
            if old != files[part] or not os.path.exists(path + '.C'):
                open(path, 'wb').write(files[part])
                jobs.append(f'{name}.{part}')
            if at is None:
                out.append(f'\tdc.w\txftRAM\n\tdc.4\tD{name}{part}\n\tdc.4\tRGBData\n\tdc.w\t512\n\tdcb.w\t2,0\n')
            else:
                out.append(f'\tdc.w\txftVRAM16\n\tdc.4\tD{name}{part}\n\tdc.4\t${at:04x}\n\tdcb.w\t3,0\n')
            data.append(f'\tSECTION\tSCR_{name}_{part},RELOC,BASE=$80000000,RORG=$400000\nD{name}{part}\n'
                        f'\timage\tRLDATA:SCR/{name}.{part}.C\n')
        out.append('\tdc.w\txftEnd\n')
        out.append(f'E{name}\n')
        for kind, x, y, w, h, at, stride, value in s.elements:
            out.append(f'\tdc.w\t{kind},{(y * 32 + x) * 2},{w * 2},{h}\n\tdc.4\tDS{name}+{at}\n\tdc.w\t{stride // 2},{value}\n')
        out.append('\tdc.w\t-1\n')
        if s.elements:
            open(os.path.join(SCR, f'{name}.S'), 'wb').write(s.layer.data)
            data.append(f'\tSECTION\tSCR_{name}_S,RELOC,BASE=$80000000,RORG=$400000\nDS{name}\n\timage\tRLDATA:SCR/{name}.S\n')
            size += len(s.layer.data)
    with concurrent.futures.ThreadPoolExecutor(8) as ex:
        list(ex.map(lambda n: m.run('XC', '-v', f'-iRLDATA:SCR/{n}', f'-oRLDATA:SCR/{n}.C'), jobs))
    p = W.pars() or ['00:00'] * 60
    import wolf_music as M
    pars_, starts, songs = [], [], M.ORDER
    for n in W.MAPS:
        ep, floor = (n - 1) // 10, (n - 1) % 10
        pars_.append(p[ep * 8 + floor] if floor < 8 else '00:00')
    out.append('ScrPars\t\t\t\t\t\t; minutes, seconds\n' + ''.join(f'\tdc.b\t{int(a[:2])},{int(a[3:])}\n' for a in pars_))
    out.append('ScrFloors\t\t\t\t\t; floor number, 1 + the episode that ends with it\n' + ''.join(
        f'\tdc.b\t{(n - 1) % 10 + 1},{(n - 1) // 10 + 1 if (n - 1) % 10 == 8 else 0}\n' for n in W.MAPS))
    for ep in range(3):
        starts.append(next((i for i, n in enumerate(W.MAPS) if (n - 1) // 10 == ep), 0))
    out.append('ScrStarts\t\t\t\t\t; first level of each episode\n\tdc.w\t' + ','.join(map(str, starts)) + '\n')
    out.append('ScrSongs\t\t\t\t\t; the music test\n' + ''.join(f'\tdc.w\t({M.MODULE[n]}<<8)|{M.song_number(n)}\n' for n in songs))
    out.append(f'sidSongs\t\tequ\t{len(songs)}\n')
    for n, k in (('Title', M.TITLE), ('Menu', 'WONDERIN'), ('Tally', M.BETWEEN), ('End', M.VICTORY)):
        out.append(f'song{n}\t\tequ\t({M.MODULE[k]}<<8)|{M.song_number(k)}\n')
    for f, text in (('wolfscr.i', out), ('wolfscrd.i', data)):
        open(os.path.join(U.FX, 'HD/source', f), 'wb').write(''.join(text).encode('latin-1'))
    size += sum(os.path.getsize(os.path.join(SCR, f)) for f in os.listdir(SCR) if f.upper().endswith('.C'))
    print(f'{len(made)} screens, {size / 1024:.0f} KB; {len(jobs)} parts packed')


def ram(t, save, once):
    """Our variables"""
    k = '\nVarsEnd\n'
    save('rlram1.a', once(t, k, k + ''.join(f'{n}\t\tds.w\t{c}\t\t; {what}\n' for n, c, what in (
        ('ScrLevel', 1, 'Level just finished'), ('ScrLines', 1, '#Lines of the Menu'), ('ScrMain', 1, 'Main Menu Line'),
        ('ScrFirst', 1, 'First Page/Episode'), ('ScrCount', 1, '#Pages'), ('ScrSong', 1, 'Music Test'),
        ('ScrGoal', 4, 'Bonus/100, Ratios'), ('ScrNow', 4, 'the same, counting up'), ('ScrNum', 25, 'Digits on Screen')))))


def engine():
    """Our screens in place of Doom's, and the way from one to the next"""
    from wolf_engine import once, save, src
    from wolf_play import now
    for f in ('title.a', 'legal.a', 'Logo2.a', 'score.a'):
        src(f)
    save('title.a', open(os.path.join(HERE, 'wolfscr.a'), encoding='latin-1').read())
    for f in ('legal.a', 'Logo2.a', 'score.a'):
        save(f, '; see title.a\n\n\tinclude\trage.i\n')
    t = now('rlram1.a')
    if 'ScrLevel' not in t:
        ram(t, save, once)
    t = now('rage.a')
    if 'WolfMenu' in t:
        return
    t = once(t, "RAGE3000\n\tmode\t'A!'\n\tlda\t#0\t\t\t\t; Start at Level E1M1\n",
             "RAGE3000\n\tjsl\tWolfMenu\t\t\t; Main Menu: which Level?\n\tbcs\tRAGE2000\n\tmode\t'A!'\n")
    t = once(t, "\tmode\t'a!'\n\tstz\t_PlayerKeys\t\t\t; No Keys\n",
             "\tmode\t'a!'\n\tstz\t_PlayerKeys\t\t\t; No Keys\n\tjsl\tWolfPsyched\t\t\t; Get Psyched!\n\tmode\t'a!'\n")
    t = once(t, "RAGE7000\n\tmode\t'ax!'\n", "RAGE7000\n\tmode\t'A!'\n\tlda\tLevel\n\tsta\tScrLevel\n\tmode\t'ax!'\n")
    t = once(t, "RAGE8100\n\tendif\n", "RAGE8100\n\tendif\n\tjsl\tWolfEnding\t\t\t; Was that the Episode's last Floor?\n"
                "\tbcc\tRAGE8200\n\tjmp\tRAGE3000\t\t\t; Yes, Main Menu\nRAGE8200\n")
    save('rage.a', t)


def main():
    if sys.argv[1:] == ['engine']:
        return engine()
    art = Art()
    made = screens(art)
    example = {'Skill': (2,), 'Sound': (2, [14]), 'Psyched': (9,),
               'Tally': (0, [5, 10, 10, 3, 0, 0, 0, 0, 1, 0, 3, 4, 0, 4, 0, 0, 1, 0, 0, 10, 5, 0, 1, 0, 0])}
    preview({k: shown(art, s, *example.get(k, ())) for k, s in made.items()}, os.path.join(W.ROOT, 'build', 'wolf_screens.png'))
    write(art, made)
    engine()


if __name__ == '__main__':
    main()
