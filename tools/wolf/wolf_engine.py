"""Wolfenstein's objects in the engine (run after doom2_art.py): one object type and one picture per object of the
original game, treasures and guns as pickups, Doom's own decorations and power-ups out.

Everything starts from the '.doom2' copies made on the first run, so it can be run again and again."""
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'heretic'), os.path.join(HERE, '..', 'doom2')]
import wolf_data as W  # noqa: E402

FX = os.path.join(W.ROOT, 'doom2-fx')
SOURCE = os.path.join(FX, 'HD', 'source')
DIAMETER = 32               # a solid decoration (Doom-FX: 48); an original tile is 64 wide
# Doom pictures no Wolfenstein level shows; their names point at the clip's picture
GONE = ('ChainSaw PlasmaGun BFG9000 RedKeyCard RedSkullKey BlueSkullKey YellowSkullKey AmmoBox Shells ShellsBox Rocket '
        'RocketBox Cell CellPack Invulnerable Berserk Invisible RadiationSuit ComputerMap LightGoggles Barrel BarrelExp '
        'FloorLamp Candelabra ColumnTechTall FlamingSkullRock TreeGray Candle FireStickTallRed PillarShortGreen '
        'ShrubBrown SkullOnPole FireStickShortBlue').split()
# engine item slot -> (code, message label, message)
PICKUPS = {
    'RocketLauncher': ('_IChainGun', 'ROCKETGUN', 'YOU GOT THE MACHINE GUN!'),
    'ChainGun': ('_IChainGun', 'CHAINGUN', 'YOU GOT THE GATLING GUN!'),
    'Clip': ('_IClip', 'CLIP', 'PICKED UP A CLIP'),
    'HealthBonus': ('_IHealthBonus', 'HEALTHBONUS', 'ATE SOME DOG FOOD. WOOF!'),
    'StimPack': ('_IStimPack', 'STIMPACK', 'ATE A HOT DINNER'),
    'Medikit': ('_IMediKit', 'MEDIKIT', 'PICKED UP A FIRST AID KIT'),
    'ArmorBonus': ('_IArmorBonus', 'ARMORBONUS', 'YOU FOUND A CROSS'),
    'ArmorGreen': ('_IArmorBonus', 'WCHALICE', 'YOU FOUND A CHALICE'),
    'ArmorBlue': ('_IArmorBonus', 'WCHEST', 'YOU FOUND A TREASURE CHEST'),
    'BackPack': ('_IArmorBonus', 'BACKPACK', 'YOU FOUND A CROWN'),
    'SoulSphere': ('_ISoulSphere', 'SUPERCHARGE', 'GOT A ONE-UP!'),
    'YellowKeyCard': ('_IKeyCardYellow', 'YELLOWKEYCARD', 'PICKED UP A GOLD KEY'),
    'BlueKeyCard': ('_IKeyCardBlue', 'BLUEKEYCARD', 'PICKED UP A SILVER KEY'),
    'Sergeant': ('_IChainGun', 'ROCKETGUN', None),                # the SS drops his machine gun
    'ChainGunner (Doom II)': ('_IClip', 'CLIP', None),            # the officer drops a clip
}
if W.SPEAR:
    GONE = [n for n in GONE if n not in ('AmmoBox', 'Berserk')]
    PICKUPS.update({'AmmoBox': ('_IWolfBox', 'WBOX', 'PICKED UP A BOX OF AMMO'), 'Berserk': ('_ISpear', 'WSPEAR', 'THE SPEAR OF DESTINY!')})
DOORS = {'DOORYELLOWLOCKED': 'YOU NEED A GOLD KEY', 'DOORBLUELOCKED': 'YOU NEED A SILVER KEY'}


def tag(code):
    return f'Wolf{code:03d}'


def first_type():
    """Engine number of the first Wolfenstein object type (they follow Doom's last)."""
    t = src('rlobjects.i')
    return len(re.findall(r'^\totMAC\tot', t[:t.index('otMax\t')], re.M))


def object_type(code):
    """Engine type number for an object code of the original maps."""
    if code in W.ITEMS:
        t = src('rlobjects.i')
        return re.findall(r'^\totMAC\tot(\w+)', t, re.M).index(W.ITEMS[code])
    return first_type() + W.DECOR.index(code)


def attributes(code):
    return 0x87 | (8 if W.OBJECTS[code][1] == 'solid' else 0)     # active, on every skill; 8 = solid


def src(name):
    p = os.path.join(SOURCE, name)
    if not os.path.exists(p + '.doom2'):
        shutil.copyfile(p, p + '.doom2')
    return open(p + '.doom2', 'rb').read().decode('latin-1').replace('\r\n', '\n')


def save(name, t):
    raw = open(os.path.join(SOURCE, name + '.doom2'), 'rb').read()
    open(os.path.join(SOURCE, name), 'wb').write((t.replace('\n', '\r\n') if b'\r\n' in raw else t).encode('latin-1'))


def once(t, old, new):
    assert t.count(old) == 1, (t.count(old), old)
    return t.replace(old, new)


def row(t, table, name, value):
    """The entry `; name` of a dc.w table"""
    at = t.index(f'\n{table}\n')
    m = re.compile(rf'^\tdc\.w\t(\S+)(\s*; {re.escape(name)})$', re.M).search(t, at)
    return t[:m.start(1)] + value + t[m.end(1):]


def pictures():
    import doom2_art as A
    import heretic_art as H
    from iff import ILBM
    import mkwall
    text = open(os.path.join(SOURCE, 'ImageList'), 'rb').read().decode('latin-1').replace('\r', '')
    entries, t = mkwall.parse_list(text), src('rlimages.i')
    if any(n == W.lump(W.DECOR[0]) for n, _ in entries):
        raise SystemExit('run doom2_art.py first: ImageList is already the Wolfenstein one')
    macs = [(m.group(1), eval(m.group(2))) for m in re.finditer(r'^\tinMAC\t(in\w+),([\d()*+]+)', t, re.M)]
    assert sum(n for _, n in macs) == len(entries), (sum(n for _, n in macs), len(entries))
    slot = {'in' + i: c for c, i in W.ITEMS.items()}
    slot = {{'inStimPak': 'inStimPak'}.get(k, k): c for k, c in slot.items()}
    keep, out, at = [], [], 0
    for name, n in macs:
        mine, at = entries[at:at + n], at + n
        if name[2:] in GONE or name in ('inShells',):
            continue
        if name in slot:
            mine = [(W.lump(slot[name]), 'RLART:IMAGES/' + W.lump(slot[name]))]
        keep.append((name, len(mine)))
        out += mine
    for c in W.DECOR:
        keep.append(('in' + tag(c), 1))
        out.append((W.lump(c), 'RLART:IMAGES/' + W.lump(c)))
    assert len(out) <= 256, len(out)
    gone = [n for n, _ in macs if n not in dict(keep)]
    head = t[:re.search(r'^\tinMAC\t', t, re.M).start()]
    tail = t[t.index('inMax\t'):]
    alias = ''.join(m.group(0) + '\n' for m in re.finditer(r'^in\w+\tequ\tin\w+[^\n]*$', t, re.M) if not m.group(0).startswith('inMax'))
    save('rlimages.i', head + ''.join(f'\tinMAC\t{n},{k}\n' for n, k in keep) + alias +
         ''.join(f'{n}\tequ\tinClip\n' for n in gone) + tail)
    open(os.path.join(SOURCE, 'ImageList'), 'w', newline='\n').write(
        '; Wolfenstein: built by tools/wolf/wolf_engine.py\n' + ''.join(f'\n{n}\n{p}\n' for n, p in out))
    w = H.Wad(W.WAD)
    rl = ILBM.read(open(os.path.join(FX, 'HD2/REALITY2/ART/BaseRGBReMap'), 'rb').read()).cmap
    remap = [H.nearest_slot(tuple(w.by['PLAYPAL'][i * 3:i * 3 + 3]), rl) for i in range(256)]
    for c in W.OBJECTS:
        open(os.path.join(FX, 'HD2/REALITY2/ART/IMAGES', W.lump(c)), 'wb').write(A.sprite_iff(w.by[W.lump(c)], remap, rl))
    print(f'pictures: {len(out)} of 256 ({len(entries)} before)')


def types():
    t = src('rlobjects.i')
    t = once(t, 'otMax\t', ''.join(f'\totMAC\tot{tag(c)}\n' for c in W.DECOR) + 'otMax\t')
    for boss, odd, odh in (('CyberDemon', 70, 96), ('SpiderDemon', 192, 88)):                     # Hitler is as big as Hans
        t = once(once(t, f'odd{boss}\t\tequ\t{odd}', f'odd{boss}\t\tequ\t48'), f'odh{boss}\t\tequ\t{odh}', f'odh{boss}\t\tequ\t56')
    if W.SPEAR:
        t = once(t, 'oddCacoDemon\t\tequ\t62', 'oddCacoDemon\t\tequ\t48')                         # the Angel of Death
    save('rlobjects.i', once(t, 'oddObstacle\t\tequ\t48', f'oddObstacle\t\tequ\t{DIAMETER}'))
    t = src('objdata.a').replace('rlodfKill|rlodfFloat)', 'rlodfKill)')                            # the fake Hitlers and the ghosts stay on the floor
    for i in W.ITEMS.values():                                    # one picture each: no blinking
        t, n = re.subn(rf'^(\tdc\.w\t\(rlodfItem[^)\n]*)(\)[^\n;]*; {i})[ \t]*$',
                       lambda m: m.group(1).replace('|rlodfAnim2', '') + m.group(2), t, flags=re.M)
        assert n == 1, i
    t = t.replace('|rlodfItemCount', '')
    for c in range(52, 57):                                       # the treasures count for the tally, nothing else does
        t, n = re.subn(rf'^(\tdc\.w\t\(rlodfItem)([^\n]*; {W.ITEMS[c]})[ \t]*$', r'\1|rlodfItemCount\2', t, flags=re.M)
        assert n == 1, c
    for i in (W.ITEMS[52], W.ITEMS[55]):                          # the cross and the crown pulse like the other treasures
        t, n = re.subn(rf'^(\tdc\.w\t\(rlodfItem[^)\n]*)(\)[^\n;]*; {i})[ \t]*$', r'\1|rlodfGlow\2', t, flags=re.M)
        assert n == 1, i
    rows = ''.join(f'\n\tdc.w\t0\t\t\t\t; {tag(c)}: {W.OBJECTS[c][0]}\n\tdc.b\toddObstacle\n\tdc.b\todhObstacle\n'
                   f'\tdc.b\tin{tag(c)}\n' for c in W.DECOR)
    i = t.index('\tLTEXT\t(((*-_ObjData)')
    save('objdata.a', t[:i].rstrip('\n') + '\n' + rows + '\n' + t[i:])


def pickups():
    t, msg = src('rlmove7.a'), src('RLMSG.A')

    def text(label, words):
        nonlocal msg
        assert len(words) <= 27, words
        for k, part in enumerate('ABC'):
            line = f"{label}MSG{part}\tdc.b\t'{words[9 * k:9 * k + 9]}',0"
            msg, n = re.subn(rf'^{label}MSG{part}\t[^\n]*$', lambda m: line, msg, flags=re.M)
            if not n:
                msg = msg.rstrip('\n') + '\n' + line + '\n'
    if not msg.count('RLMSGSEND'):
        msg = re.sub(r'\n\s*END\s*$', '\n', msg)
    for name, (code, label, words) in PICKUPS.items():
        t = row(t, '_RLItemCode', {'StimPack': 'StimPack'}.get(name, name), f'<({code})')
        for part in 'ABC':
            t = row(t, f'_RLItemMsg{part}', name, f'<{label}MSG{part}')
        if words:
            text(label, words)
    for label, words in DOORS.items():
        text(label, words)
    save('rlmove7.a', t)
    save('RLMSG.A', msg)
    t = src('rlmove8.a')
    t = once(t, '_IHealthBonus\n\tmove\tr4,#-1\t\t\t\t; +1%\n\tmove\tr1,#200\t\t\t\t; Max 200%\n\twith\tr11\n\tbra\t_IHealth2\n\tto\tr12\n',
             '_IHealthBonus\n\tmove\tr4,#-4\t\t\t\t; dog food: +4%\n\tmove\tr12,#<_RM7XY1000\n\tbra\t_IHealth\n\tnop\n')
    t = once(t, '_IArmorBonus\n\tmove\tr4,#1\t', '_IArmorBonus\n\tmove\tr4,#0\t')          # treasure: no armor
    t = once(t, '_IClip\n\tmove\tr4,#5\n', '_IClip\n\tmove\tr4,#8\n')
    save('rlmove8.a', t)


def slots():
    """Switch on this cartridge's floors and name them in the automap."""
    names = W.SLOTS
    t = src('rage.i')
    for k, s in enumerate(names):
        t, n = re.subn(rf'^(use{s}\t+var\t)[01]\b', rf'\g<1>{int(k < len(W.MAPS))}', t, count=1, flags=re.M)
        assert n == 1, s
    save('rage.i', t)
    t = src('rllevels.a')
    at = t.index('EMNames\n') + 8
    old = re.match(r'(?:\tdc\.b\t"[^\n]*\n)+', t[at:]).group(0)
    new = [W.label(n) for n in W.MAPS]
    new += ['-'] * (old.count('\n') - len(new))
    save('rllevels.a', t[:at] + ''.join(f'\tdc.b\t"{n}",0\n' for n in new) + t[at + len(old):])


def order():
    """Floors 1-8, then the boss; the secret floor 10 comes from floor 1, 1, 7 (episodes 4-6: 3, 5, 3) and goes on to the next.
    Spear of Destiny: 1-18 and then 21; 19 and 20 are the secret ones"""
    t = src('rage.a')
    i = t.index('NextLevelI\n', t.index('NextLevelI\n') + 1) if t.count('NextLevelI\n') > 1 else t.index('NextLevelI\n')
    at = {n: k for k, n in enumerate(W.MAPS)}
    nxt = [min(k + 1, len(W.MAPS) - 1) for k in range(30)]         # (after a boss: the main menu)
    for a, b in [way[1:] for way in W.SECRET_WAYS] + ([(18, 21)] if W.SPEAR else []):     # (the Spear is on 18)
        if a in at:
            nxt[at[a]] = at.get(b, 0)
    end = t.index('\n', t.index('; E3M1->E3M8', i))
    t = t[:i] + 'NextLevelI\n' + ''.join('\tdc.b\t' + ', '.join(f'{v:02d}' for v in nxt[e:e + 9]) + '\n' for e in (0, 9, 18, 27)) + t[end + 1:]
    first, second, third = [*(way[:2] for way in W.SECRET_WAYS), W.SECRET_WAYS[-1][:2]][:3]
    for old, a, b in (('8\t\t\t\t; E1M3->E1M9\n\tcpy\t#2\n', *first), ('17\t\t\t\t; E2M3->E2M9\n\tcpy\t#11\n', *second)):
        t = once(t, '\tlda\t#' + old, f'\tlda\t#{at.get(b, 0)}\t\t\t\t; floor {a} -> floor {b}\n\tcpy\t#{at.get(a, 99)}\n')
    t = once(t, '\tlda\t#26\t\t\t\t; E3M6->E3M9\n', f'\tlda\t#{at.get(third[1], 0)}\t\t\t\t; floor {third[0]} -> floor {third[1]}\n')
    t = once(t, '\tcmp\t#27\t\t\t\t; GAME OVER?\n', '\tcmp\t#30\t\t\t\t; GAME OVER?\n')
    a, b = t.index('ContLevelI\t'), t.index(';<<< Doom II ContLevelI')
    t = t[:a] + 'ContLevelI\t\t\t\t\t; (no level is a later part of another)\n\tdcb.b\t31,0\n' + t[b:]
    save('rage.a', t)


def limits():
    t = src('rle.i')
    for name, old, new in (('MaxRLFObjects', 180, W.MAX_FIXED), ('MaxRLMObjects', 100, W.MAX_MOVABLE)):
        t, n = re.subn(rf'^({name}\s+equ\s+){old}\b', rf'\g<1>{new}', t, flags=re.M)
        assert n == 1, name
    if W.BIG:
        for name, old, new in (('MaxRLLines', 1118, W.MAX_LINES), ('MaxRLVertexes', 1056, W.MAX_VERTEXES),
                               ('MaxRLVSegs', 168, W.MAX_SEEN)):
            t, n = re.subn(rf'^({name}\s+equ\s+){old}\b', rf'\g<1>{new}', t, flags=re.M)
            assert n == 1, name
        # objects, targets and lists are pointers below $8000 (from there on the engine reads them as "none": no shot
        # hits). What is only looked up by a wall's number goes behind the list of the walls seen.
        a = src('rlram7.a')
        i, j = a.index('_RLLineFlags\t'), a.index(';\nPlayerObject')
        lines = a[i:j]
        a = a[:i] + a[j:]
        a = once(a, '\n_RLVSegListE\n', '\n_RLVSegListE\n;\n' + lines)
        a = once(a, "\tLTEXT\t((_RLMObjectsE-$700000)>>15)", "\tLTEXT\t((RAM7DEnd-$700000)>>15)")
        save('rlram7.a', a)
    save('rle.i', t)


if __name__ == '__main__':
    limits()
    pictures()
    types()
    pickups()
    order()
    slots()
    print('objects:', len(W.DECOR), 'decorations,', len(W.ITEMS), 'pickups; first type', first_type())
