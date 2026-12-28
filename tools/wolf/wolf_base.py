"""Writes build/BASE.WAD. The engine's general patches (tools/doom2) were written for Doom II and look for its lumps, though
nothing of them is left in the finished cartridge. This file has lumps with the names they ask for: one-colour
pictures, clicks for sounds, a few notes for songs. The 256 colours are those of the engine's own source (DOOM-FX)."""
import glob
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'heretic')]
from iff import ILBM  # noqa: E402
import wolf_data as W  # noqa: E402

FORK = 'DOOM-FX-master/DOOM-FX-master_community_fork'
SONGS = ('RUNNIN STALKS COUNTD BETWEE DOOM THE_DA SHAWN DDTBLU IN_CIT DEAD STLKS2 DM2TTL DM2INT READ_M').split()
SAME = {'STLKS2': 'STALKS'}
GUNS = {'SHT2': 'ABCDEFGHIJ', 'SGN2': 'A'}


def picture(w, h, colour=100, left=None, top=None):
    """A Doom picture lump of one colour"""
    col, y = b'', 0
    while y < h:
        n = min(128, h - y)
        col += bytes([y, n, colour]) + bytes([colour]) * n + bytes([colour])
        y += n
    col += b'\xff'
    left, top = w // 2 if left is None else left, h if top is None else top
    return struct.pack('<4h', w, h, left, top) + struct.pack(f'<{w}I', *(8 + 4 * w + len(col) * i for i in range(w))) + col * w


def sound(k):
    """A short click (DMX format, 11025 a second)"""
    n, v = 2048, 40503 + k
    out = bytearray()
    for i in range(n):
        v = v * 75 % 65537
        out.append(128 + round((v % 201 - 100) * (1 - i / n) ** 2))
    return struct.pack('<HHI', 3, 11025, n) + bytes(out)


def song(k):
    """Eight notes (MUS format)"""
    score = bytes([0x40, 0, 0])
    for i in range(8):
        n = 48 + (k * 5 + i * 3) % 24
        score += bytes([0x90, n | 0x80, 100, 35]) + bytes([0x80, n, 35])
    score += b'\x60'
    return b'MUS\x1a' + struct.pack('<6H', len(score), 18, 1, 0, 1, 0) + struct.pack('<H', 0) + score


def main():
    rgb = ILBM.read(open(os.path.join(FORK, 'HD2/REALITY2/ART/BaseRGBReMap'), 'rb').read()).cmap
    tools = ''.join(open(f, encoding='utf-8').read() for f in
                    sorted(glob.glob(os.path.join(HERE, '..', 'doom2', '*.py'))) + [os.path.join(HERE, '..', 'heretic', 'heretic_sfx.py')])
    sounds = sorted(set(re.findall(r"'(DS[A-Z0-9]{2,6})'", tools)))
    sprites = {n: (32, 48) for n in re.findall(r"'([A-Z][A-Z0-9]{3}[A-Z][0-9](?:[A-Z][0-9])?)'", tools)}
    sprites.update({g + f + '0': (64, 64) for g, frames in GUNS.items() for f in frames})
    out = [('PLAYPAL', bytes(v for c in rgb for v in c)), ('COLORMAP', bytes(range(256)) * 34)]
    names = ['SKY1', 'SKY2', 'SKY3']
    at = 4 + 4 * len(names)
    out += [('TEXTURE1', struct.pack('<4I', len(names), *(at + 32 * k for k in range(len(names)))) + b''.join(
            struct.pack('<8sIhhIH', n.encode(), 0, 128, 128, 0, 1) + struct.pack('<5H', 0, 0, 0, 1, 0) for n in names)),
            ('PNAMES', struct.pack('<I8s', 1, b'PSKY'))]
    out += [('D_' + s, song(SONGS.index(SAME.get(s, s)))) for s in SONGS]
    out += [(s, sound(k)) for k, s in enumerate(sounds)]
    out += [('TITLEPIC', picture(320, 200)), ('INTERPIC', picture(320, 200))]
    out += [('S_START', b'')] + [(n, picture(*s)) for n, s in sorted(sprites.items())] + [('S_END', b'')]
    out += [('P_START', b''), ('PSKY', picture(128, 128)), ('P_END', b'')]
    out += [('F_START', b''), ('F_SKY1', bytes(4096)), ('F_END', b'')]
    os.makedirs(os.path.dirname(W.BASE), exist_ok=True)
    body, dirs = bytearray(), []
    for n, d in out:
        dirs.append(struct.pack('<II8s', 12 + len(body), len(d), n.encode()))
        body += d
    open(W.BASE, 'wb').write(struct.pack('<4sII', b'IWAD', len(out), 12 + len(body)) + body + b''.join(dirs))
    print(f'{W.BASE}: {len(sounds)} sounds, {len(sprites)} sprites, {len(SONGS)} songs, all placeholders')


if __name__ == '__main__':
    main()
