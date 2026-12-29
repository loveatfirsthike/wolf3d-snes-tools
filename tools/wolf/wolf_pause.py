#!/usr/bin/env python3
"""The menu behind the Start button, in the DOS game's style: a dark red panel, its lettering and the gun as cursor.

  Back to Game, Restart Floor, Sharp View, Music, Sound, End Game (to the main menu), Cheats (with a floor for each floor in the ROM).

Pictures: tiles and maps in COMP/MainMenu, CheatMenu and LevelMenu, and the cursor, COMP/MenuSkulls.def0.
Code: rlmenus.a and rage.a. Run after wolf_play.py, wolf_screens.py and the levels (amiga.art makes Doom's menus), from the project folder."""
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'amirun')]
import amiga                                                               # noqa: E402
import wolf_hud as U                                                       # noqa: E402
import wolf_data as W                                                      # noqa: E402
from wolf_art import MENU                                                  # noqa: E402
from wolf_engine import once, save                                         # noqa: E402
from wolf_play import between, now                                         # noqa: E402
from wolf_screens import BIG, P, PANEL, SMALL, Art                        # noqa: E402

COLS, ROWS = 32, 14
FLOOR, LETTER, HEAD = 63, 59, 56                                           # colours of the game: palette 3 ...
RED, LIGHT, SHADE = 46, 39, 38                                             # ... and 2, where no letters are
AT = (20, 55)                                                              # the picture's corner on the screen
GREYS = {2: 1, 12: 5, 11: 8, 10: 13, 9: 19, 8: 28}                         # of the gun, sprite palette 1; colour: brightness 0-31
assert {FLOOR, LETTER, HEAD, RED, LIGHT, SHADE} | {144 + k for k in GREYS} == set(MENU)    # or the palette may change them
CELL = 28                                                                  # Off/On wait here, right of the 3D window


class Sheet:
    def __init__(self, art, left, right, rows):
        self.art, self.px = art, [[0] * (COLS * 8) for _ in range(ROWS * 8)]
        for y in range(rows * 8):
            for x in range(left * 8, right * 8 + 8):
                edge = y < 8 or y >= rows * 8 - 8 or x < left * 8 + 8 or x >= right * 8
                self.px[y][x] = RED if edge else FLOOR
        x0, x1, y1 = left * 8 + 3, right * 8 + 4, rows * 8 - 4
        for y in range(rows * 8):
            for x in range(left * 8, right * 8 + 8):
                if x < x0 or x > x1 or y < 3 or y > y1:
                    self.px[y][x] = 0
                elif y == 3 or x == x0:
                    self.px[y][x] = SHADE
                if (y == y1 and x0 <= x <= x1) or (x == x1 and 3 <= y <= y1):
                    self.px[y][x] = LIGHT

    def text(self, s, x, y, c=LETTER, font=BIG):
        for ch in s:
            g = self.art.glyph(font, ch)
            for yy, row in enumerate(g):
                for xx, v in enumerate(row):
                    if v:
                        self.px[y + yy][x + xx] = c
            x += len(g[0])
        return x

    def switch(self, y, col, n=0):
        """Off and On, one above the other out of sight; the engine copies one of them to column `col`. n: which switch"""
        for k, s in enumerate(('Off', 'On')):
            top = n * 32 + k * 16
            for yy in range(top, top + 16):
                self.px[yy][CELL * 8:CELL * 8 + 32] = [FLOOR] * 32
            self.text(s, CELL * 8, top + y % 8)
        return n << 12 | (y // 8) * 32 + col

    def save(self, name):
        """-> COMP/name.def0 and .map0 (tile 0 is see-through)"""
        tiles, words = {bytes(32): 0}, []
        for ty in range(ROWS):
            for tx in range(COLS):
                cell = [r[tx * 8:tx * 8 + 8] for r in self.px[ty * 8:ty * 8 + 8]]
                pal = {v // 16 for r in cell for v in r if v}
                assert len(pal) <= 1, (name, tx, ty)
                words.append(0x2000 | max(pal, default=0) << 10 | tiles.setdefault(tile(cell), len(tiles)))
        assert len(tiles) <= 256, (name, len(tiles))
        pack(name + '.def0', b''.join(tiles))
        pack(name + '.map0', struct.pack(f'<{len(words)}H', *words))


def tile(cell):
    """8 x 8 colours -> 4 bits per pixel, as the SNES wants them"""
    return bytes(sum((cell[y][x] >> k & 1) << (7 - x) for x in range(8)) for a in (0, 2) for y in range(8) for k in (a, a + 1))


def pack(name, data):
    m = amiga.Amiga(U.FX, os.path.join(W.ROOT, 'build', 'wolf_pause.log'))
    open(m.path('RLDATA:ART/' + name), 'wb').write(data)
    old = m.path('RLDATA:COMP/' + name)
    if os.path.exists(old):
        os.remove(old)
    m.run('XC', '-v', f'-iRLDATA:ART/{name}', f'-oRLDATA:COMP/{name}')


def item(code, x, y, extra='0,0', what=''):
    return f'\tdc.w\t<({code}-1)\t\t\t; {what}\n\tdc.w\t\t{extra},({y + AT[1] - 1}<<8)+{x + AT[0] - 18}\n'


def place(n):
    """Column and line of a floor in the menu"""
    return divmod(n - 1, 7) if W.SPEAR else ((n - 1) // 10 - W.FIRST, (n - 1) % 10)


def pictures(art):
    """-> the items of the three menus"""
    lines = [8 + 16 * i for i in range(6)]
    out = {}
    s, x = Sheet(art, 2, 24, 14), 56
    items = ''
    main = (('Back to Game', '_RLMMCBack'), ('Restart Floor', '_RLMMCReStartLevel'), ('Sharp View:', 'Sharp'), ('Music:', 'Music'),
            ('Sound:', 'Sounds'), ('End Game', '_RLMMCEndGame'), ('Cheats', '_RLMMCCheats'))
    for i, (label, code) in enumerate(main):
        y = (7, 20, 34, 48, 64, 78, 91)[i]                                 # the switches near the top of a tile
        s.text(label, x, y)
        if code[0] != '_':
            at = s.switch(y, 20 if code == 'Sharp' else 15, i - 2)
            e = item('_RLMenuToggle', x, y, f'_{code}On,{at}', label).split('\n', 1)
            items += f'{e[0]}\n_RLMainMenu{code}Data\n{e[1]}'
        else:
            items += item(code, x, y, what=label)
    out['MainMenu'] = items
    s.save('MainMenu')
    s = Sheet(art, 2, 24, 14)
    items = ''
    for y, (label, code) in zip(lines, (('God Mode:', ''), ('Full Health', '_RLCMCHealth'), ('Give Weapons', '_RLCMCArms'),
                                        ('Give Keys', '_RLCMCKeys'), ('Choose Floor', '_RLCMCLevelMenu'), ('', '_RLCMCSpare'))):
        s.text(label, x, y)
        if not code:
            e = item('_RLMenuToggle', x, y, f'_CheatGod,{s.switch(y, 18)}', label).split('\n', 1)
            items += f'{e[0]}\n_RLCheatMenuGodData\n{e[1]}'
        else:
            items += item(code, x, y, what=label)
    out['CheatMenu'] = items
    s.save('CheatMenu')
    s = Sheet(art, 0, 26, 14)
    items = ''
    for ep in range(3):
        s.text(('Floors', '', '')[ep] if W.SPEAR else f'Episode {W.FIRST + ep + 1}', 16 + 64 * ep, 8, HEAD, SMALL)
    for n in W.MAPS:
        ep, floor = place(n)
        x, y = 24 + 64 * ep, 18 + 8 * floor
        s.text(f'Floor {n if W.SPEAR else floor + 1}', x, y, LETTER, SMALL)
        items += item('_RLLMCLevel', x, y - 2, what=W.label(n).capitalize())
    out['LevelMenu'] = items
    s.save('LevelMenu')
    return out


def cursor(art):
    """The gun, 16 x 16 in two equal frames, in the greys of the second sprite palette, in its own pixels"""
    p = [[None if v == PANEL else sum(art.pal[v]) / 3 / 8 for v in r] for r in art.pic(P['gun'])]
    left = min(x for r in p for x, v in enumerate(r) if v is not None)
    rows = [y for y, r in enumerate(p) if any(v is not None for v in r)]
    greys = GREYS
    px, top = [[0] * 16 for _ in range(16)], (16 - len(rows)) // 2
    for y in rows:
        r = p[y][left:left + 12] + p[y][left + 15:left + 19]               # a barrel 3 pixels shorter
        px[top + y - rows[0]] = [0 if v is None else min(greys, key=lambda k: abs(greys[k] - v)) for v in r]
    return b''.join(tile([r[tx:tx + 8] for r in px[ty:ty + 8]]) for ty in (0, 8) for tx in (0, 8, 0, 8))


SWITCH = """_RLMenuToggle2
	lda	[MenuData],y			; Get Variable to Update
	sta	Temp
	lda	(Temp)
	and	#$0001
	beq	_RLMT200
	lda	#(2*32*2)			; Off/On: 4x2 Characters, one above the other
_RLMT200
	sta	Temp
	iny					; Get VRAM Address to Update
	iny
	lda	[MenuData],y			; Upper 4 Bits: Switch#
	lsr	a
	lsr	a
	lsr	a
	lsr	a
	and	#$0f00
	clc
	adc	Temp
	tax
	lda	[MenuData],y
	and	#$0fff
	clc
	adc	#(vmMAP2+(4*32*2/2))
	sta	Temp
	jsr	_RLMenuWaitVBlank		; Wait for VBlank
	mode	'A!'
%s	clc
	rts


"""


def code(items):
    t = now('rlmenus.a')
    copy = ''
    for row in range(2):
        copy += '\tlda\tTemp\n' + ('\tclc\n\tadc\t#32\n' if row else '') + '\tsta\tVMADDL\n'
        copy += ''.join(f'\tlda\t>MenuDeCompBuffer+(({row}*32+{CELL}+{k})*2),x\n\tsta\tVMDATAL\n' for k in range(4))
    t = between(t, '\n_RLMenuToggle2\n', ';\n;\t* * * * * * *       MAIN MENU CODE ', '\n' + SWITCH % copy)
    t = between(t, ';\n;\t>>>   NEW GAME   <<<\n', ';\n;\t>>>   WEAPON CYCLE   <<<\n', """;
;	>>>   BACK TO GAME   <<<
;
	mode	'AX'
_RLMMCBack
	sec					; EXIT MENUS
	rts
;
;	>>>   END GAME   <<<
;
	mode	'AX'
_RLMMCEndGame
	lda	#60				; MAIN MENU!
	sta	!(ExitLevel+RLSNESGSUXVarsO)
	sec
	rts
""")
    t = once(t, "_RLMMCInit\n", "_RLMMCInit\n\tldy\t#(_RLMainMenuSharpData-_RLMainMenuData)\t ; Sharp View On/Off\n\tjsr\t_RLMenuToggle2\n")
    t = once(t, "_RLCMCMainMenu\n\tlda\t#4\n", "_RLCMCMainMenu\n\tlda\t#6\n")
    # Doom's skill menu goes
    t = between(t, ';\n;\t* * * * * * *       SKILL MENU CODE ', ';\n;\t* * * * * * *       MENU SKULLS ', '')
    t = between(t, ';\n;\t* * * * * * *       SKILL MENU       ', ';\n;\t* * * * * * *       HERETIC CHEATS MENU       ', '')
    t = between(t, ';\n;\t* * * * * * *       SKILL MENU DATA ', ';\n;\t* * * * * * *       HERETIC CHEAT: CHEAT MENU DATA ', '')
    for name, start in (('MainMenu', '_RLMainMenuData\n\tdc.l'), ('CheatMenu', '_RLCheatMenuData\n\tdc.l'), ('LevelMenu', '_RLLevelMenuData\n\tdc.l')):
        i = t.index(start)
        i = t.index('\tdc.b\t', i)
        j = t.index(';\n', t.index('#Items', i) + 7)
        n = items[name].count('<(')
        t = t[:i] + f'\tdc.b\t{n}\t\t\t\t\t; #Items\n' + items[name] + t[j:]
        i = t.index(f'\nRL{name}HDMATM\n') + 1
        j = t.index('; END\n', i) + 6
        t = t[:i] + f"RL{name}HDMATM\n\tdc.b\t127\t\t\t\t; BG1+BG2+OBJ\n\tdc.b\t$13\n\tdc.b\t(RLVIntTop+((14+4)*8))-127\n" \
            "\tdc.b\t$13\n\tdc.b\t$01\t\t\t\t; BG1+BG2+OBJ at StatusBar\n\tdc.b\t$13\n\tdc.b\t$00\t\t\t\t; END\n" + t[j:]
    # the floors: left and right change the episode
    side = []
    for i, n in enumerate(W.MAPS):
        ep, floor = place(n)
        go = []
        for step in (-1, 1):
            to = i
            for k in (1, 2):
                e = (ep + step * k) % 3
                have = [j for j, m in enumerate(W.MAPS) if place(m)[0] == e]
                if have:
                    to = min(have, key=lambda j: abs(place(W.MAPS[j])[1] - floor))
                    break
            go.append(to)
        side.append(go)
    i = t.index('_RLLevelMenuData\n\tdc.l')
    j = t.index('\tdc.w\t0\t', i)
    t = t[:j] + '\tdc.w\t(joyLEFT),<(_RLLMCLeft-1)\t\t; Other Episode\n\tdc.w\t(joyRIGHT),<(_RLLMCRight-1)\n' + t[j:]
    t = between(t, ';\n;\t>>>   LEVEL SELECT: LEFT/RIGHT', ';\n;\t>>>   LEVEL SELECT: START LEVEL', """;
;	>>>   LEVEL SELECT: LEFT/RIGHT = OTHER EPISODE   <<<
;
	mode	'AX'
_RLLMCLeft
	lda	MenuItem
	asl	a
	tax
	lda	>_RLLMCSides,x
	bra	_RLLMCS200
_RLLMCRight
	lda	MenuItem
	asl	a
	tax
	lda	>_RLLMCSides+1,x
_RLLMCS200
	and	#$00ff
	sta	MenuItem
	clc					; STAY IN MENU
	rts
_RLLMCSides
""" + ''.join(f'\tdc.b\t{a},{b}\n' for a, b in side))
    i = t.index('_RLLMCInit\n\tlda')
    t = t[:i] + re.sub(r'\tcmp\t#\d+\n', f'\tcmp\t#{len(W.MAPS)}\n', t[i:], count=1)
    t = once(t, '\tldy\t#$31\n\tsty\tOAMDATA\n', '\tldy\t#$33\t\t\t\t; Palette 1: greys\n\tsty\tOAMDATA\n')
    save('rlmenus.a', t)
    t = now('rage.a')
    if 'RAGE7250' not in t:
        t = once(t, "RAGE7300\n\tcmp\t#51", "RAGE7300\n\tcmp\t#60\t\t\t\t; END GAME: Main Menu\n\tbne\tRAGE7250\n\tjmp\tRAGE3000\nRAGE7250\n\tcmp\t#51")
        save('rage.a', t)


def main():
    art = Art()
    items = pictures(art)
    code(items)
    pack('MenuSkulls.def0', cursor(art))
    print('the Start menu:', ', '.join(f'{k} {v.count("<(")} lines' for k, v in items.items()))


if __name__ == '__main__':
    main()
