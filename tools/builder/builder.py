#!/usr/bin/env python3
"""Wolfenstein FX Builder: the part behind the window (builder.c). Also works on its own:

  builder.py status                      what is there and what is missing
  builder.py add FILE_OR_FOLDER...       take the files of Wolfenstein 3D and Spear of Destiny, DOOM2.WAD or the
                                         DOOM-FX zip, wherever they are
  builder.py engine                      download the DOOM-FX engine from GitHub
  builder.py build VERSION...            build these versions -> the ROMs folder: classic, enhanced (the Original Missions),
                                         nocturnal-classic, nocturnal-enhanced, spear-classic, spear-enhanced

Lines for the window:  @item <wolf|spear|wad|engine> <ok|warn|no|free> <text>   @progress <0-1000> <text>   @done <text>
@error <text>   @note <text>   @browser <address> (the download failed: offer it in the web browser)
Nothing here is a copy of a game: the player brings the files, and they never leave the computer.

Another game or mission pack later: a row in GAMES for its files, rows in CARTS for its cartridges, and its options in
builder.c.
"""
import collections
import hashlib
import io
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))                   # the folder that holds tools/
OUT = os.path.join(os.path.dirname(ROOT) if os.path.basename(ROOT) == 'files' else ROOT, 'ROMs')
sys.path.insert(0, os.path.join(ROOT, 'tools', 'wolf'))
import wolf_data as W  # noqa: E402

WAD = os.path.join(ROOT, 'Doom II', 'DOOM2.WAD')
WAD_MD5 = '30e3c2d0350b67bfbf47271970b74b2f'
# a game: its name, the ending of its files, where they go, the name its program gets here, the entries in its VGAHEAD that
# the tools know, and the checksums of the release they were made with
Game = collections.namedtuple('Game', 'name ending folder program pictures files')
GAMES = {'wolf': Game('Wolfenstein 3D', '.WL6', os.path.join(ROOT, 'WOLFENSTEIN', 'DOS', 'Wolfenstein 3D'), 'WOLF3D.EXE', 150, {
    'AUDIOHED': 'a41af25a2f193e7d4afbcc4301b3d1ce', 'AUDIOT': '2385b488b18f8721633e5b2bdf054853',
    'GAMEMAPS': 'a4e73706e100dc0cadfb02d23de46481', 'MAPHEAD': 'b8d2a78bc7c50da7ec9ab1d94f7975e1',
    'VGADICT': 'dec8939cff5a4ec27ae7b43e8f52ec28', 'VGAGRAPH': '8b40b5b785f898e229bf1c2f2e3ee003',
    'VGAHEAD': '8e75e3ffb842ed3d08abe6ffea97b231', 'VSWAP': 'b8ff4997461bafa5ef2a94c11f9de001'}),
    'spear': Game('Spear of Destiny', '.SOD', os.path.join(ROOT, 'WOLFENSTEIN', 'DOS', 'Spear of Destiny'), 'SPEAR.EXE', 170, {
        'AUDIOHED': '6e914d15335125872737718470061ad8', 'AUDIOT': '10020fce0f04d21bd07b1b5b951c360a',
        'GAMEMAPS': '04f16534235b4b57fc379d5709f88f4a', 'MAPHEAD': '276c79a4a6419db6b23e7699e41cb9fa',
        'VGADICT': '30b11372b9ec6bc06289eb3e9b2ef0b9', 'VGAGRAPH': '3b85f170098fb48d91d8bedd0cac4e0d',
        'VGAHEAD': 'fb75007a1167bba05c4acadf90bc30d8', 'VSWAP': 'b1dac0a8786c7cdbb09331a4eba00652'})}
# Newer editions of Spear of Destiny come with two more missions. The .SOD files are then those of the mission played last,
# and the original's lie next to them as .SD1.
FIRST_MISSION = '.SD1'
ENDINGS = tuple(g.ending for g in GAMES.values()) + (FIRST_MISSION,)
MISSION = 'the maps of an add-on for Spear of Destiny (Return to Danger or The Ultimate Challenge)'
OTHERS = {'.WL1': 'the shareware version of Wolfenstein 3D. The builder needs the full game, with files ending in .WL6',
          '.SDM': 'the Spear of Destiny demo. The builder needs the full game, with files ending in .SOD',
          '.SD2': MISSION, '.SD3': MISSION}
# a cartridge: the name of its ROM, the game it comes from, does it need DOOM2.WAD, what build.py is told
Cart = collections.namedtuple('Cart', 'rom game doom2 options')
CARTS = {'classic': Cart('Wolfenstein FX - Classic', 'wolf', False, ('--classic',)),
         'enhanced': Cart('Wolfenstein FX - Enhanced', 'wolf', True, ()),
         'nocturnal-classic': Cart('Wolfenstein FX Nocturnal Missions - Classic', 'wolf', False, ('--game', 'nocturnal', '--classic')),
         'nocturnal-enhanced': Cart('Wolfenstein FX Nocturnal Missions - Enhanced', 'wolf', True, ('--game', 'nocturnal')),
         'spear-classic': Cart('Spear of Destiny FX - Classic', 'spear', False, ('--game', 'spear', '--classic')),
         'spear-enhanced': Cart('Spear of Destiny FX - Enhanced', 'spear', True, ('--game', 'spear'))}
COMMIT = 'bc5ff3e33838e7c39fb16ca82fdac4c8a8620f58'
ENGINE_URL = f'https://github.com/Sunlitspace542/DOOM-FX/archive/{COMMIT}.zip'
ENGINE = os.path.join(ROOT, 'DOOM-FX-master', 'DOOM-FX-master_community_fork')
ENGINE_PARTS = ('ACCESS', 'HD', 'HD2', 'HD3')
ENGINE_SUM = '1a7a80853a5ab4972add6952ed3ec1712b165a57'
SECONDS = {'Setting up the engine': 22, 'Reading the Wolfenstein files': 34, 'Walls, monsters and items': 6,
           'Music and sounds': 29, 'Title, menus and texts': 16, 'Levels': 2, 'Packing the pictures': 3,
           'Converting the levels': 7, 'Putting the cartridge together': 49}


class Problem(Exception):
    pass


class NoDownload(Exception):
    pass


def tell(kind, *words):
    print('@' + kind, *words, flush=True)


def digest(path, how):
    h = hashlib.new(how)
    with open(path, 'rb') as f:
        while b := f.read(1 << 20):
            h.update(b)
    return h.hexdigest()


# ---- what is there ----
def remembered(path, how):
    """The checksum of a file taken in earlier (<file>.sum, written by take)."""
    try:
        size, value = open(path + '.sum').read().split()
        if int(size) == os.path.getsize(path):
            return value
    except (OSError, ValueError):
        pass
    value = digest(path, how)
    open(path + '.sum', 'w').write(f'{os.path.getsize(path)} {value}')
    return value


def readable(g, folder):
    """Do the programs in this folder hold what the tools read from them: colours, ceilings and par times?"""
    W.SPEAR = g is GAMES['spear']
    try:
        W.palette(folder)
        W.ceilings(folder=folder)
        return bool(W.pars(folder))
    except (SystemExit, OSError):
        return False


def missing(g):
    return [n + g.ending for n in g.files if not os.path.exists(os.path.join(g.folder, n + g.ending))]


def look(g):
    """-> (is it there: ok, warn, no, or free for nothing at all; the words for it)"""
    gone, program = missing(g), os.path.exists(os.path.join(g.folder, g.program))
    if not gone and program:
        good = all(remembered(os.path.join(g.folder, n + g.ending), 'md5') == h for n, h in g.files.items())
        return ('ok', f'{g.name}: all files are there') if good else ('warn', f'{g.name}: another release, may not work')
    if not gone:
        return 'no', f'{g.name}: now the program is missing, {g.program}'
    if len(gone) < len(g.files) or program:
        names = gone[0] if len(gone) == 1 else ', '.join(n.split('.')[0] for n in gone) if len(gone) < 4 else f'{len(gone)} of its {g.ending} files'
        return 'no', f'{g.name}: still missing {names}'
    return 'free', f'{g.name}: drop your game folder here'


def status(say=True):
    seen = {k: look(g) for k, g in GAMES.items()}
    have, text = ({k: v[i] for k, v in seen.items()} for i in (0, 1))
    if set(have.values()) == {'free'}:                          # one of the games it must be
        have = dict.fromkeys(have, 'no')
    have.update(wad='free', engine='no')
    text.update(engine='DOOM-FX engine: click Download, or drop its zip here', wad='DOOM2.WAD: only needed for Enhanced')
    if os.path.exists(WAD):
        good = remembered(WAD, 'md5') == WAD_MD5
        have['wad'] = 'ok' if good else 'warn'
        text['wad'] = 'DOOM2.WAD: version 1.9' if good else 'DOOM2.WAD: not the 1.9 version, may not work'
    if os.path.exists(os.path.join(ENGINE, 'complete')):
        have['engine'], text['engine'] = 'ok', 'DOOM-FX engine: ready'
    if say:
        for k in have:
            tell('item', k, have[k], text[k])
    return have


# ---- taking files in ----
def put(src, dst):
    """Copy a file (or an open one) into place; never leaves half a file behind."""
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if isinstance(src, str) and os.path.exists(dst) and os.path.samefile(src, dst):
        return
    with (open(src, 'rb') if isinstance(src, str) else src) as f, open(dst + '.part', 'wb') as g:
        shutil.copyfileobj(f, g, 1 << 20)
    os.replace(dst + '.part', dst)
    if os.path.exists(dst + '.sum'):
        os.remove(dst + '.sum')


def engine_top(names):
    """The folder inside a zip that holds the engine, or None."""
    for n in names:
        if n.endswith('HD3/REALITY/binaries/RIPDOOM'):
            return n[:-len('HD3/REALITY/binaries/RIPDOOM')]
    return None


def add_engine(z, top):
    part = ENGINE + '.part'
    if os.path.isdir(part):
        shutil.rmtree(part)
    files = sorted(n for n in z.namelist() if not n.endswith('/') and n[len(top):].split('/')[0] in ENGINE_PARTS
                   and n.startswith(top))
    lines = []
    for i, n in enumerate(files):
        rel = n[len(top):]
        dst = os.path.normpath(os.path.join(part, rel))
        if not dst.startswith(part + os.sep):
            raise Problem('This zip is not a DOOM-FX download.')
        data = z.read(n)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, 'wb') as f:
            f.write(data)
        lines.append(f'{rel} {hashlib.sha1(data).hexdigest()}\n')
        if i % 100 == 0:
            tell('progress', 1000 * i // len(files), 'Unpacking the engine')
    total = hashlib.sha1(''.join(lines).encode()).hexdigest()
    if total != ENGINE_SUM:
        shutil.rmtree(part)
        raise Problem('This is a different version of the DOOM-FX engine. The Download button gets the right one.')
    if os.path.isdir(ENGINE):
        shutil.rmtree(ENGINE)
    open(os.path.join(part, 'complete'), 'w').write(COMMIT)
    for wait in (1, 2, 4, 0):                                   # a virus scanner may still be reading the new files
        try:
            return os.rename(part, ENGINE)
        except PermissionError:
            if not wait:
                raise
            time.sleep(wait)


def add_wad(path):
    with open(path, 'rb') as f:
        head = f.read(12)
        count, at = struct.unpack_from('<2i', head, 4)
        f.seek(max(0, at))
        names = {f.read(16)[8:].rstrip(b'\0') for _ in range(min(max(0, count), 20000))}
    if head[:4] != b'IWAD':
        raise Problem(f'{os.path.basename(path)} is an add-on, not the game itself. The builder needs DOOM2.WAD.')
    if 'MAP31'.encode() not in names:
        raise Problem(f'{os.path.basename(path)} is another game. The builder needs DOOM2.WAD.')
    if digest(path, 'md5') != WAD_MD5:
        if os.path.exists(WAD) and remembered(WAD, 'md5') == WAD_MD5:
            raise Problem(f'{os.path.basename(path)} is not Doom II version 1.9. Keeping the DOOM2.WAD you gave before.')
        tell('note', f'This DOOM2.WAD has {os.path.getsize(path):,} bytes. The builder was made for the original version 1.9 '
             'with 14,943,400 bytes; other editions, like the new re-release, are untested.')
    put(path, WAD)


def add_program(data, games=tuple(GAMES.values())):
    """One .exe: taken for each of the games if the tools find in it what they need. -> for how many"""
    n = 0
    for g in games:
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, g.program), 'wb') as f:
                f.write(data)
            fits = readable(g, d)
        if fits:
            put(io.BytesIO(data), os.path.join(g.folder, g.program))
            n += 1
    return n


def add_game(g, got):
    """got: {NAME.ENDING: function that reads it}, all from one folder (or zip). Takes the game's files. -> how many"""
    spear = g is GAMES['spear']
    if f'VGAHEAD{g.ending}' in got and len(got[f'VGAHEAD{g.ending}']()) // 3 != g.pictures:
        raise Problem(f'This is a different release of {g.name}, whose pictures are numbered differently. The builder needs '
                      + ('the one where VGAHEAD.SOD has 510 bytes and VGAGRAPH.SOD has 947,979 bytes.' if spear else
                         'version 1.4, where VGAHEAD.WL6 has 450 bytes and VGAGRAPH.WL6 has 275,774 bytes.'))
    n, old, kept, mission = 0, [], [], False
    for name, right in g.files.items():
        there = os.path.join(g.folder, name + g.ending)
        found = [got[name + e]() for e in ((FIRST_MISSION, g.ending) if spear else (g.ending,)) if name + e in got]
        if not found:
            continue
        data = next((d for d in found if hashlib.md5(d).hexdigest() == right), found[0])
        good = hashlib.md5(data).hexdigest() == right
        if not good and os.path.exists(there) and remembered(there, 'md5') == right:
            kept.append(name + g.ending)
            n += 1
            continue
        if not good and spear and name in ('GAMEMAPS', 'MAPHEAD', 'VSWAP') and add_on(got):
            mission = True
            n += 1
            continue
        if not good:
            old.append(name + g.ending)
        put(io.BytesIO(data), there)
        n += 1
    if old:
        tell('note', f'These files are not from the release of {g.name} the builder was made for: {", ".join(old)}. Other '
             'releases are untested.')
    if kept and not (spear and add_on(got)):
        tell('note', f'From another release: {", ".join(kept)}. Keeping what you gave before.')
    if mission:
        MISSIONS.append(g)
    return n


MISSIONS = []                                                   # add-on maps seen on the way


def add_on(got):
    """Are these the maps of one of the two add-on missions? Their MAPHEAD is much shorter than the original's."""
    return 'MAPHEAD.SOD' in got and len(got['MAPHEAD.SOD']()) < 200 and 'MAPHEAD' + FIRST_MISSION not in got


def take(files):
    """add_game for the games these files belong to, and their programs if still missing. -> how many files it took"""
    got, n = {name.upper(): read for name, read in files.items()}, 0
    exes = sorted(f for f in got if f.endswith('.EXE'))
    for g in GAMES.values():
        mine = any(f.endswith(g.ending) or g is GAMES['spear'] and f.endswith(FIRST_MISSION) for f in got)
        n += add_game(g, got) if mine else 0
        if (mine or g.program in got) and not os.path.exists(os.path.join(g.folder, g.program)):
            n += any(add_program(got[f](), (g,)) for f in sorted(exes, key=lambda f: (f != g.program, f)))
    return n


def reader(path):
    def read():
        if os.path.getsize(path) > 20_000_000:                  # no program of 1992, and no .WL6
            return b''
        with open(path, 'rb') as f:
            return f.read()
    return read


def folder(d):
    return {f: reader(os.path.join(d, f)) for f in os.listdir(d) if os.path.isfile(os.path.join(d, f))}


def other(names):
    """What it is instead, if there are only files of another game."""
    for ending, what in OTHERS.items():
        if any(n.upper().endswith(ending) for n in names):
            return what
    return None


def add_zip(path):
    """A zip with the game, with DOOM2.WAD, or the DOOM-FX fork. True if there was something in it."""
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if not n.endswith('/')]
        top = engine_top(names)
        if top is not None:
            add_engine(z, top)
            return True
        found, dirs = 0, {}
        for n in names:
            d, _, f = n.rpartition('/')
            if z.getinfo(n).file_size < 20_000_000:
                dirs.setdefault(d, {})[f] = lambda n=n: z.read(n)
            if f.upper() == 'DOOM2.WAD':
                with tempfile.TemporaryDirectory() as t:
                    with z.open(n) as a, open(os.path.join(t, 'DOOM2.WAD'), 'wb') as b:
                        shutil.copyfileobj(a, b, 1 << 20)
                    add_wad(os.path.join(t, 'DOOM2.WAD'))
                found += 1
        found += sum(take(fs) for fs in dirs.values() if any(f.upper().endswith(ENDINGS) for f in fs))
        if not found and other(names):
            raise Problem(f'This is {other(names)}.')
        return bool(found)


def add_folder(path):
    if os.path.exists(os.path.join(path, 'HD3', 'REALITY', 'binaries', 'RIPDOOM')):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as z:
            for part in ENGINE_PARTS:
                for d, _, fs in os.walk(os.path.join(path, part)):
                    for f in fs:
                        p = os.path.join(d, f)
                        z.write(p, os.path.relpath(p, path).replace('\\', '/'))
        buf.seek(0)
        with zipfile.ZipFile(buf) as z:
            add_engine(z, '')
        return
    hits, seen, programs = 0, set(), []
    for d, ds, fs in os.walk(path):
        if os.path.relpath(d, path).count(os.sep) >= 3:
            ds.clear()
        seen.update(fs)
        if any(f.upper().endswith(ENDINGS) for f in fs):
            hits += take(folder(d))
        elif {g.program for g in GAMES.values()} & {f.upper() for f in fs}:           # some shops keep the program next to the data's folder
            programs.append(d)
        for f in fs:
            if f.upper() == 'DOOM2.WAD':
                add_wad(os.path.join(d, f))
                hits += 1
    for d in programs:
        hits += take({f: r for f, r in folder(d).items() if f.lower().endswith('.exe')})
    if not hits:
        name = os.path.basename(path.rstrip('\\/'))
        raise Problem(f'This is {other(seen)}.' if other(seen) else f'Nothing the builder needs in the folder {name}.')


def add(paths):
    singles = {}                                                # single files, by folder: they belong together
    for path in paths:
        name = os.path.basename(path.rstrip('\\/'))
        tell('progress', 0, f'Looking at {name}')
        if os.path.isdir(path):
            add_folder(path)
            continue
        with open(path, 'rb') as f:
            magic = f.read(6)
        if name.upper().endswith(ENDINGS) or magic[:2] == b'MZ':
            singles.setdefault(os.path.dirname(os.path.abspath(path)), []).append(name)
        elif magic[1:4] == b'WAD':
            add_wad(path)
        elif magic[:2] == b'PK':
            if not add_zip(path):
                raise Problem(f'Nothing the builder needs in {name}.')
        elif magic in (b"7z\xbc\xaf'\x1c", b'Rar!\x1a\x07'):
            raise Problem(f'Please unpack {name} first, then drop the unpacked folder here.')
        elif other([name]):
            raise Problem(f'{name} is from {other([name])}.')
        else:
            raise Problem(f'{name} is not something the builder needs.')
    for d, names in singles.items():
        near = folder(d)
        if any(n.upper().endswith(ENDINGS) for n in names):     # one of a game's files: its neighbours come along
            if not take(near):
                raise Problem(f'{names[0]} is not one of the files the builder needs.')
        for n in names:
            if n.lower().endswith('.exe') and not add_program(near[n]()):
                raise Problem(f"The builder can't find the game's colours in {n}. It needs the program of the DOS game, "
                              'WOLF3D.EXE or SPEAR.EXE. Installers and other programs do not work.')
    for g in MISSIONS[:1]:
        if any(n + g.ending in missing(g) for n in ('GAMEMAPS', 'MAPHEAD', 'VSWAP')):
            raise Problem(f'These are {MISSION}. The builder needs the original Spear of Destiny.')


def fetch(url):
    """The file at url. Windows' own curl first: it uses Windows' certificate checks. Python's stumble over expired
    certificates that Windows keeps (seen with GitHub's download server), so they are only the second choice."""
    def told(n):                                                # GitHub doesn't say how big it is: about 22 MB
        tell('progress', min(990, n // 23000), f'Downloading the DOOM-FX engine: {n / 1e6:.0f} MB')

    def drain(f):
        buf = io.BytesIO()
        while b := f.read(1 << 18):
            buf.write(b)
            told(buf.tell())
        return buf
    why = ''
    curl = os.path.join(os.environ.get('SystemRoot', 'C:\\Windows'), 'System32', 'curl.exe')
    if os.path.exists(curl):
        with tempfile.TemporaryFile() as err:
            p = subprocess.Popen([curl, '-q', '-fsSL', '--connect-timeout', '30', '--speed-limit', '1000', '--speed-time', '60',
                                  url], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=err,
                                 creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            buf = drain(p.stdout)
            if p.wait() == 0:
                return buf
            err.seek(0)
            why = err.read().decode('utf-8', 'replace').strip()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'wolfenstein-fx-builder'}), timeout=60) as r:
            return drain(r)
    except OSError as e:
        with open(os.path.join(ROOT, 'error.log'), 'w', encoding='utf-8') as f:
            f.write(f'{url}\n{why}\n{e}\n')
        raise NoDownload


def get_engine():
    tell('progress', 0, 'Downloading the DOOM-FX engine from GitHub')
    buf = fetch(ENGINE_URL)
    buf.seek(0)
    if not zipfile.is_zipfile(buf):
        raise Problem('GitHub sent something that is not the engine. Please try again later.')
    with zipfile.ZipFile(buf) as z:
        top = engine_top(z.namelist())
        if top is None:
            raise Problem('GitHub sent something that is not the engine. Please try again later.')
        add_engine(z, top)


# ---- building ----
def build(names):
    if os.path.basename(ROOT) != 'files':                       # it starts from fresh trees: never in a working copy
        raise Problem('This only builds in the packaged builder. In the repository use tools/wolf/build.py.')
    have = status(say=False)
    for k, g in GAMES.items():
        if have[k] in ('no', 'free') and any(CARTS[n].game == k for n in names):
            raise Problem(f'The files of {g.name} are not complete yet.')
    if have['engine'] == 'no':
        raise Problem('The DOOM-FX engine is still missing.')
    if have['wad'] == 'free' and any(CARTS[n].doom2 for n in names):
        raise Problem('The Enhanced versions need a DOOM2.WAD.')
    if len(ROOT) > 140:
        raise Problem('This folder is too deep for Windows. Please move the builder to a shorter place, such as C:\\WolfFX.')
    if shutil.disk_usage(ROOT).free < 1_000_000_000:
        raise Problem('Please free some disk space first: the builder needs about 1 GB while it works.')
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(os.path.join(ROOT, 'build'), exist_ok=True)
    total, t = len(names) * sum(SECONDS.values()), time.time()
    env = dict(os.environ, PYTHONIOENCODING='utf-8')
    for k, name in enumerate(names):
        cart, made = CARTS[name], f'build/{name}.sfc'
        p = subprocess.Popen([sys.executable, '-E', '-s', '-P', '-B', 'tools/wolf/build.py', '--fresh', '-o', made, *cart.options],
                             cwd=ROOT, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        lines = []
        for line in io.TextIOWrapper(p.stdout, encoding='utf-8', errors='replace'):
            lines.append(line.rstrip())
            step = re.sub(r'^\[ *\d+ s\] ', '', lines[-1])
            if step in SECONDS:
                before = list(SECONDS.values())[:list(SECONDS).index(step)]
                tell('progress', 1000 * (k * sum(SECONDS.values()) + sum(before)) // total, f'{k + 1} of {len(names)}: {step}' if len(names) > 1 else step)
        if p.wait():
            why = next((x for x in reversed(lines) if x.strip()), 'no reason given')
            with open(os.path.join(ROOT, 'error.log'), 'w', encoding='utf-8') as f:
                f.write('\n'.join(lines))
            raise Problem(f'{cart.rom} could not be built: {why[:300]} (details: {os.path.join(ROOT, "error.log")})')
        shutil.move(os.path.join(ROOT, made), os.path.join(OUT, cart.rom + '.sfc'))
        shutil.rmtree(os.path.join(ROOT, 'doom2-fx'), ignore_errors=True)       # 60 MB of leftovers
    tell('done', f'{len(names)} ROM{"s" * (len(names) > 1)} ready ({(time.time() - t) / 60:.0f} min). Have fun!')


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    cmd, args = (sys.argv[1] if len(sys.argv) > 1 else ''), sys.argv[2:]
    try:
        if cmd == 'add' and args:
            add(args)
        elif cmd == 'engine':
            get_engine()
        elif cmd == 'build' and args and set(args) <= set(CARTS):
            build([c for c in CARTS if c in args])
        elif cmd != 'status':
            sys.exit(__doc__)
    except Problem as e:
        status()
        tell('error', e)
        sys.exit(1)
    except NoDownload:
        status()
        tell('browser', ENGINE_URL)
        sys.exit(1)
    except FileNotFoundError as e:
        status()
        tell('error', f'{e.filename} is not there any more.')
        sys.exit(1)
    except PermissionError as e:
        status()
        tell('error', f'Windows does not let the builder write or read {e.filename}. Is it open in another program, or is '
             'the builder in a protected folder?')
        sys.exit(1)
    except Exception as e:                                      # a bug: say so, with the details in a file
        with open(os.path.join(ROOT, 'error.log'), 'w', encoding='utf-8') as f:
            f.write(traceback.format_exc())
        status()
        tell('error', f'Something unexpected went wrong: {type(e).__name__}: {e} (details in {os.path.join(ROOT, "error.log")})')
        sys.exit(1)
    status()


if __name__ == '__main__':
    main()
