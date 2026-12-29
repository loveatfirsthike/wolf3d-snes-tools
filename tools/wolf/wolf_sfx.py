"""Wolfenstein's sound effects: the DOS game's digital sounds (VSWAP) and, where it has none, its AdLib effects.

Doom's effect table is rebuilt from scratch: one effect, instrument and wave per sound, any distance (the engine sets
the volume). The short ones that must never be late stay in sound RAM, all others are streamed from the cartridge.
Run after wolf_music.py, which leaves the songs in the tree's MUSIC_*.songs.
"""
import math
import os
import re
import struct
import sys
from fractions import Fraction

import numpy as np
from scipy.signal import butter, resample_poly, sosfiltfilt

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'heretic')]
import heretic_mus_to_snes as hm  # noqa: E402
import heretic_sfx as hs  # noqa: E402
import snes_music as sm  # noqa: E402
import wolf_audio as A  # noqa: E402
import wolf_data as W  # noqa: E402
from wolf_engine import FX, once, row, save, src  # noqa: E402
from wolf_music import SOUND_MODULES  # noqa: E402
from wolf_play import now  # noqa: E402

FORK_MUSIC = os.path.join(W.ROOT, 'DOOM-FX-master/DOOM-FX-master_community_fork/HD2/REALITY2/DATA/MUSIC')
MUSIC = os.path.join(FX, 'HD2/REALITY2/DATA/MUSIC')
NOTE, STREAM_MAX, MIN_HZ, TOP_HZ, TAIL_DB = 300, 3321, 4400, 11025, -32
RESIDENT = (0x2908, 0x5E27)             # Doom's resident samples lay here
RECORDS = (0x5E27, 0x61E1)              # ... and its 106 effect records here
FIRST_KEPT = 106                        # the logo's own effect
SHOT, VOICE, SMALL = 1.0, .85, .6       # loudness

# name: (digital sound or AdLib effect, loudness, in sound RAM, fixed effect number the engine's code uses)
D, L = 'digital', 'adlib'
SOUNDS = {
    'NoWay': (L, 20, SMALL, 1, 0), 'MenuPick': (L, 32, SMALL, 1, 3),
    'Ammo': (L, 31, SMALL, 1, 5), 'Hurt': (D, 14, VOICE, 1, 8), 'Knife': (L, 23, SMALL, 1, 20),
    'Pistol': (D, 5, SHOT, 1, 25), 'MachineGun': (D, 4, SHOT, 1, None), 'Gatling': (D, 6, SHOT, 1, None),
    'MenuMove': (L, 5, SMALL, 1, None),
    'Dead': (L, 9, VOICE, 0, None), 'LevelDone': (D, 30, VOICE, 0, 4),
    'Scream1': (D, 12, VOICE, 0, None), 'Scream2': (D, 13, VOICE, 0, None), 'Scream3': (D, 34, VOICE, 0, None),
    'Scream4': (D, 35, VOICE, 0, None), 'Scream5': (D, 40, VOICE, 0, None), 'Scream6': (D, 41, VOICE, 0, None),
    'Scream7': (D, 42, VOICE, 0, None), 'Scream8': (D, 13, VOICE, 0, None),          # these eight follow each other
    'Halt': (D, 0, VOICE, 0, None), 'GuardShot': (D, 21, SHOT, 0, None),
    'Schutzstaffel': (D, 7, VOICE, 0, None), 'SSShot': (D, 11, SHOT, 0, None), 'Leben': (D, 20, VOICE, 0, None),
    'Spion': (D, 27, VOICE, 0, None), 'Officer': (D, 28, VOICE, 0, None),
    'Bark': (D, 1, VOICE, 0, None), 'Bite': (D, 29, VOICE, 0, None), 'DogDies': (D, 16, VOICE, 0, None),
    'MutantDies': (D, 17, VOICE, 0, None),
    'GutenTag': (D, 8, VOICE, 0, None), 'BossShot': (D, 10, SHOT, 0, None), 'Mutti': (D, 9, VOICE, 0, None),
    'Schabbs': (D, 25, VOICE, 0, None), 'Throw': (L, 8, VOICE, 0, None), 'MeinGott': (D, 24, VOICE, 0, None),
    'TotHund': (D, 23, VOICE, 0, None), 'Flame': (L, 69, VOICE, 0, None), 'FakeDies': (D, 26, VOICE, 0, None),
    'Die': (D, 18, VOICE, 0, None), 'Scheist': (D, 33, VOICE, 0, None), 'Eva': (D, 19, VOICE, 0, None),
    'DoorOpen': (D, 3, SHOT, 0, None), 'DoorClose': (D, 2, SHOT, 0, None), 'PushWall': (D, 15, VOICE, 0, None),
    'Cross': (L, 35, SMALL, 0, None), 'Chalice': (L, 36, SMALL, 0, None), 'Chest': (L, 37, SMALL, 0, None),
    'Crown': (L, 45, SMALL, 0, None), 'OneUp': (L, 44, SMALL, 0, None), 'Food': (L, 33, SMALL, 0, None),
    'MediKit': (L, 34, SMALL, 0, None), 'Slurp': (D, 22, VOICE, 0, None), 'Yeah': (D, 32, VOICE, 0, None), 'Key': (L, 12, SMALL, 0, None),
    'GetMachineGun': (L, 30, SMALL, 0, None), 'GetGatling': (L, 38, SMALL, 0, None),
}
if W.NOCTURNAL:
    for _n in ('Schabbs', 'Throw', 'MeinGott', 'TotHund', 'Flame', 'FakeDies', 'Die', 'Scheist', 'Eva'):
        del SOUNDS[_n]
    SOUNDS.update({'Eine': (D, 37, VOICE, 0, None), 'Donner': (D, 36, VOICE, 0, None), 'Kein': (D, 43, VOICE, 0, None),
                   'Mein': (D, 44, VOICE, 0, None), 'Erlauben': (D, 38, VOICE, 0, None), 'Rose': (D, 45, VOICE, 0, None),
                   'Rocket': (L, 85, SHOT, 0, None), 'RocketHit': (L, 86, SHOT, 0, None)})
if W.SPEAR:                                              # its digital sounds have other numbers
    _to = {**{k: k for k in range(8)}, 10: 8, 11: 9, 12: 10, 13: 11, 14: 12, 15: 13, 16: 14, 17: 15, 20: 16, 21: 17, 22: 18, 27: 19,
           28: 20, 29: 21, 30: 22, 34: 23, 35: 24, 39: 25, 40: 26, 41: 27, 42: 28}
    for _n in ('Schabbs', 'Throw', 'MeinGott', 'TotHund', 'Flame', 'FakeDies', 'Die', 'Scheist', 'Eva', 'GutenTag', 'Mutti', 'Yeah'):
        del SOUNDS[_n]
    SOUNDS = {n: (k, _to[v] if k == D else v, *rest) for n, (k, v, *rest) in SOUNDS.items()}
    SOUNDS.update({n: (D, v, VOICE, 0, None) for n, v in (('Trans', 29), ('TransDies', 30), ('Wilhelm', 31), ('WilhelmDies', 32),
                                                         ('UberDies', 33), ('Knight', 34), ('KnightDies', 35), ('Angel', 36), ('AngelDies', 37))})
    SOUNDS.update({n: (L, v, k, 0, None) for n, v, k in (('Rocket', 8, SHOT), ('RocketHit', 1, SHOT), ('Spark', 69, VOICE), ('Tired', 80, VOICE),
                                                        ('Spectre', 3, VOICE), ('SpectreFades', 62, VOICE), ('Box', 64, SMALL))})
    SOUNDS['GotSpear'] = (D, 39, VOICE, 0, None)
EFFECT = {}
for _n, _s in SOUNDS.items():
    if _s[4] is not None:
        EFFECT[_n] = _s[4]
_free = [e for e in range(1, FIRST_KEPT) if e not in EFFECT.values()]
_i = next(i for i in range(len(_free)) if _free[i + 7] == _free[i] + 7)
for _k in range(8):
    EFFECT[f'Scream{_k + 1}'] = _free[_i + _k]
_free = [e for e in _free if e not in EFFECT.values()]
for _n in SOUNDS:
    if _n not in EFFECT:
        EFFECT[_n] = _free.pop(0)
SILENT = 0xFF

# object -> sounds when it wakes, bites, shoots, is hurt, dies (None: silent, as in the DOS game)
CAST = {
    'Soldier': ('Halt', None, 'GuardShot', None, 'Scream1'), 'ChainGunner': ('Spion', None, 'GuardShot', None, 'Officer'),
    'Sergeant': ('Schutzstaffel', None, 'SSShot', None, 'Leben'), 'Demon': ('Bark', 'Bite', None, None, 'DogDies'),
    'Trooper': (None, 'GuardShot', 'GuardShot', None, 'MutantDies'), 'HellKnight': ('GutenTag', 'BossShot', 'BossShot', None, 'Mutti'),
    'Revenant': ('Schabbs', 'Throw', 'Throw', None, 'MeinGott'), 'CacoDemon': ('TotHund', 'Flame', 'Flame', None, 'FakeDies'),
    'RevMissile': ('Throw',), 'FireBall2': ('Flame',),
    'PainElemental': ('Yeah',),                          # BJ himself, see wolf_cam.py
    'CyberDemon': ('Die', 'BossShot', 'BossShot', None, 'Scheist'), 'SpiderDemon': ('Die', 'BossShot', 'BossShot', None, 'Eva'),
}
if W.NOCTURNAL:                                          # Giftmacher, Gretel, Fettgesicht; no false Hitler
    CAST.update({'Revenant': ('Eine', 'Rocket', 'Rocket', None, 'Donner'), 'SpiderDemon': ('Kein', 'BossShot', 'BossShot', None, 'Mein'),
                 'CyberDemon': ('Erlauben', 'BossShot', 'BossShot', None, 'Rose'), 'RevMissile': ('Rocket', None, None, None, 'RocketHit'),
                 'CacoDemon': (None,) * 5, 'FireBall2': (None,)})
if W.SPEAR:
    CAST.update({'HellKnight': ('Trans', 'BossShot', 'BossShot', None, 'TransDies'), 'Revenant': ('Wilhelm', 'BossShot', 'BossShot', None, 'WilhelmDies'),
                 'SpiderDemon': (None, 'BossShot', 'BossShot', None, 'UberDies'), 'CyberDemon': ('Knight', 'BossShot', 'BossShot', None, 'KnightDies'),
                 'CacoDemon': ('Angel', 'Tired', None, None, 'AngelDies'), 'LostSoul': ('Spectre', None, None, None, 'SpectreFades'),
                 'RevMissile': ('Rocket', None, None, None, 'RocketHit'), 'FireBall2': ('Spark', None, None, None, None)})
    del CAST['PainElemental']
ITEMS = {'Soldier': 'Ammo', 'ChainGunner (Doom II)': 'Ammo', 'Clip': 'Ammo', 'Sergeant': 'GetMachineGun', 'ShotGun': 'GetMachineGun',
         'RocketLauncher': 'GetMachineGun', 'ChainGun': 'GetGatling', 'ArmorBonus': 'Cross', 'ArmorGreen': 'Chalice',
         'ArmorBlue': 'Chest', 'BackPack': 'Crown', 'SoulSphere': 'OneUp', 'StimPack': 'Food', 'Medikit': 'MediKit',
         'HealthBonus': 'Food', **{k: 'Key' for k in ('RedKeyCard', 'BlueKeyCard', 'YellowKeyCard', 'RedSkullKey', 'YellowSkullKey',
                                                     'BlueSkullKey')}}
if W.SPEAR:
    ITEMS.update({'AmmoBox': 'Box', 'Berserk': 'GotSpear'})


def sample(kind, n):
    """-> (samples, Hz, highest frequency worth keeping)"""
    if kind == D:
        return A.digi(n) * 256, A.DIGI_HZ, A.DIGI_HZ / 2
    pcm = A.adlib(n) * 32767
    pcm = sosfiltfilt(butter(2, 50, 'highpass', fs=A.CHIP_HZ, output='sos'), pcm)       # half waves push the speaker off centre
    s = np.abs(np.fft.rfft(pcm)) ** 2
    top = np.searchsorted(np.cumsum(s), .99 * s.sum()) * A.CHIP_HZ / len(pcm)
    return pcm, A.CHIP_HZ, top


def fit(pcm, hz, top, room, loud, low=MIN_HZ, high=TOP_HZ):
    """-> (BRR bytes, Hz, seconds)"""
    n = hz // 50
    env = np.array([np.abs(pcm[i:i + n]).max() for i in range(0, len(pcm), n)])
    heard = np.nonzero(env > env.max() * 10 ** (TAIL_DB / 20))[0]
    pcm = pcm[max(0, heard[0]) * n:(heard[-1] + 1) * n].copy()
    pcm[-hz // 100:] *= np.linspace(1, 0, len(pcm[-hz // 100:]))
    blocks = (room - 3) // 9
    rate = min(hz, high, max(low, 2.3 * top), blocks * 16 / (len(pcm) / hz))
    rate = max(rate, low)
    f = Fraction(rate / hz).limit_denominator(300)
    out = resample_poly(pcm, f.numerator, f.denominator) if f != 1 else pcm
    rate = hz * f.numerator / f.denominator
    if len(out) > blocks * 16:
        out = out[:blocks * 16]
        out[-len(out) // 4:] *= np.linspace(1, 0, len(out[-len(out) // 4:]))
    out = out * loud / math.sqrt(np.mean(out ** 2))
    if np.abs(out).max() > 30000:
        out = np.clip(out, -45000, 45000)
        out *= 30000 / np.abs(out).max()
    out = np.concatenate([out, np.zeros(-len(out) % 16)])
    return sm.brr_encode([int(round(v)) for v in out]), rate, len(out) / rate


def audio():
    doom = sm.Blob.load(FORK_MUSIC)
    base = sm.Blob({k: open(os.path.join(MUSIC, k + '.songs'), 'rb').read() for k in ('MUSIC_I', 'MUSIC_L', 'MUSIC_T', 'MUSIC_C')})
    ram, mask = doom.apu_image(0)
    clean = bytes(ram)
    bfx, bsn = (sm.w16(ram, sm.ARRAYBASE + sm.ARRAYS[k]) for k in ('bfx', 'bsn'))
    loudness = hs.wave_rms(doom.chunk(doom.groups(32 + 11)[0][1][0])[3:])           # Doom's shotgun

    # instruments and waves no song of the cartridge loads (a song brings the table entries it needs)
    songs = bytearray(0x10000)
    for m in range(1, len(base.index)):
        if m not in SOUND_MODULES:
            for at, data in base.module_blocks(m):
                songs[at:at + len(data)] = b'\1' * len(data)
    instruments = [i for i in range(99) if i < 35 or not any(songs[bsn + 2 * i:bsn + 2 * i + 2])]
    waves = [w for w in [*range(10, 37), *range(69, 80), *range(37, 69)] if not any(songs[sm.SOURCEDIR + 4 * w:sm.SOURCEDIR + 4 * w + 4])]
    stay = list(range(1, 10))

    ram[RESIDENT[0]:RECORDS[1]] = bytes(RECORDS[1] - RESIDENT[0])
    at, rec = RESIDENT[0], RECORDS[0]
    spare = RECORDS[1]
    streams, report = [], []
    for name, (kind, n, loud, resident, _) in SOUNDS.items():
        pcm, hz, top = sample(kind, n)
        brr, rate, secs = fit(pcm, hz, top, STREAM_MAX, loud * loudness, *((2700, 7200) if resident else (MIN_HZ, TOP_HZ)))     # (thuds)
        blob = struct.pack('<hB', round(240 * math.log2(rate / hs.BASE_HZ)) - NOTE, 0x40) + brr
        wave = (stay if resident else waves).pop(0)
        if resident:
            assert at + len(blob) <= RESIDENT[1], (name, hex(at), len(blob))
            ram[at:at + len(blob)] = blob
            struct.pack_into('<HH', ram, sm.SOURCEDIR + 4 * wave, at + 3, at + 3)
            at += len(blob)
        else:
            struct.pack_into('<HH', ram, sm.SOURCEDIR + 4 * wave, hs.BLAST + 3, hs.BLAST + 3)
            streams.append((name, wave, blob))
        b = instruments.pop(0)
        if b >= 35:
            spare -= 6
            struct.pack_into('<H', ram, bsn + 2 * b, spare)
        q = sm.w16(ram, bsn + 2 * b)
        ram[q:q + 6] = bytes((0, 0x7F, wave, 0, 0x32, 0))               # plain sample, full volume
        struct.pack_into('<BBBHhBB', ram, rec, 1, b, 127, min(0x7FFF, math.ceil(secs * hs.TICKS_PER_S) + 2), NOTE, 0xA0, 0xFF)
        struct.pack_into('<H', ram, bfx + 2 * EFFECT[name], rec)
        rec += 9
        report.append(f'{EFFECT[name]:3} {name:14} {kind} {n:2} wave {wave:2} {"stays " if resident else "stream"} {rate:6.0f} Hz '
                      f'{secs:.2f} of {len(pcm) / hz:.2f} s {len(blob):5} bytes')
    first = sm.w16(ram, bfx + 2 * EFFECT['NoWay'])
    for e in set(range(FIRST_KEPT)) - set(EFFECT.values()):
        struct.pack_into('<H', ram, bfx + 2 * e, first)
    assert rec <= spare, (rec, spare)
    # Doom's upload skips the table entries it leaves to the songs; ours has all of the wave, effect and instrument tables
    tables = 0x1F04, 0x2232
    mask[tables[0]:tables[1]] = b'\1' * (tables[1] - tables[0])
    blocks = [(at_, len(d)) for at_, d in doom.module_blocks(0) if not tables[0] <= at_ < tables[1]] + [(tables[0], tables[1] - tables[0])]
    bad = [hex(i) for i in range(0x10000) if ram[i] != clean[i] and not mask[i]]
    assert not bad, ('patched bytes outside module 0', len(bad), bad[:20])

    where = {}
    modules = list(SOUND_MODULES)
    groups = {m: [] for m in modules}
    for k, s in enumerate(streams):
        groups[modules[k % len(modules)]].append(s)

    def module(m):
        def make(pk):
            for name, _, blob in groups[m]:
                where[name] = pk.add(blob, compress=False)
            return [(hs.BLAST, [where[groups[m][0][0]]])]
        return make
    files = hm.repack(base, {0: [(at_, [bytes(ram[at_:at_ + n_])]) for at_, n_ in sorted(blocks)]},
                      {m: module(m) for m in modules})
    new = sm.Blob(files)
    O = bytearray(open(os.path.join(FORK_MUSIC, 'MUSIC_O'), 'rb').read())
    O[:6 * FIRST_KEPT] = bytes(6 * FIRST_KEPT)
    for name, wave, blob in streams:
        addr, size = new.chunks[where[name]]
        assert new.C[addr - sm.ROM_BASE:addr - sm.ROM_BASE + size] == blob, name
        struct.pack_into('<BBBBH', O, 6 * EFFECT[name], wave, addr & 255, addr >> 8 & 255, addr >> 16, len(blob))
    files['MUSIC_O'] = bytes(O)
    assert bytes(new.apu_image(0)[0]) == bytes(ram)
    for m in range(1, len(base.index)):
        assert m in modules or new.module_blocks(m) == base.module_blocks(m), m
    for k, v in files.items():
        open(os.path.join(MUSIC, k), 'wb').write(v)
    assert SOUNDS and [n for n, _, _ in streams][0] == 'Dead' and streams[0][1] == WAVE_FIRST
    print('\n'.join(report), f'\n{len(instruments)} instruments and {len(waves)} waves left')
    print(f'{len(SOUNDS)} sounds; sound RAM {at - RESIDENT[0]} of {RESIDENT[1] - RESIDENT[0]} bytes; streamed '
          f'{sum(len(b) for _, _, b in streams)} bytes; all music and sound {len(files["MUSIC_C"])} (was {len(base.C)})')


def engine():
    # one table entry per sound; Doom's names that are left point at the silent one
    t = src('rlsound3.a')
    head = t[:t.index('_RLSoundEffects\n')]
    names = re.findall(r'^(sx\w+)', t, flags=re.M)
    doors = {'sxDoorOpen': 'DoorOpen', 'sxDoorClose': 'DoorClose'}
    entry = lambda label, e: f'{label}\n\tdc.b\t$ff,{e}\n'  # noqa: E731
    save('rlsound3.a', head + '_RLSoundEffects\n' + ''.join(entry('wx' + n, e) for n, e in EFFECT.items()) +
         ''.join(entry(k, EFFECT[v]) for k, v in doors.items()) +
         ''.join(f'{n}\n' for n in dict.fromkeys(names) if n not in doors) + entry('wxSilent', SILENT))

    t = now('objdata2.a')
    for obj, sounds in CAST.items():
        i = t.index(f'\nmod{obj}\n')
        j = t.find('\nmod', i + 5)
        part = t[i:j]
        lines = part.split('\n')
        at = next(k for k, x in enumerate(lines) if '<sx' in x)         # the waking sound comes first
        for k, s in enumerate(sounds):
            assert lines[at + k].startswith('\tdc.w\t'), (obj, lines[at + k])
            lines[at + k] = f'\tdc.w\t<wx{s or "Silent"}'
        t = t[:i] + '\n'.join(lines) + t[j:]
    save('objdata2.a', t)

    # queue: skip the silent sound, take turns with the guards' screams
    t = src('rlram1.a')
    save('rlram1.a', once(t, 'TSounds\t\t\tds.b\t(MaxRLTSounds', 'ScreamCount\t\tds.w\t1\t\t; Wolfenstein: whose turn it is\n;\n'
                             'TSounds\t\t\tds.b\t(MaxRLTSounds'))
    t = src('rlsound.a')
    t = once(t, '\tlda\tRLSNESSounds+rlseEffect,y\t; Get SoundEffect Effect#\n\tand\t#$00ff\n', f'''\tlda	RLSNESSounds+rlseEffect,y	; Get SoundEffect Effect#
	and	#$00ff
	cmp	#{SILENT}				; Silent?
	bne	_RIUSQ2100
	jmp	_RIUSQ9500
_RIUSQ2100
	cmp	#{EFFECT['Scream1']}				; A Guard dies: eight Screams take turns
	bne	_RIUSQ2200
	lda	ScreamCount
	inc	a
	and	#7
	sta	ScreamCount
	clc
	adc	#{EFFECT['Scream1']}
	mode	'a!'
	sta	RLSNESSounds+rlseEffect,y
	mode	'A!'
_RIUSQ2200
''')
    t = once(t, '\tcmp\t#9\t\t\t\t; The BFG? It takes the oldest sound\'s place\n', f'\tcmp\t#{WAVE_FIRST}\t\t\t\t; BJ dies: takes the oldest sound\'s place\n')
    save('rlsound.a', t)

    # secret walls are doors that stay open
    t = src('rldoors.a')
    t = once(t, '\tmove\tr3,#<(sxDoorOpen-1)\t\t; Sound Effect#\n', '''\tldw	(rTaskData)			; Doors close again (state 0), secret walls don't
	moves	r0,r0
	beq	_TDoorOpen8
	nop
	move	r3,#<(wxPushWall-1)
	iwt	r15,#<_TPlatformSound
	nop
_TDoorOpen8
	move	r3,#<(sxDoorOpen-1)		; Sound Effect#
''')
    save('rldoors.a', t)

    # each item its own sound
    t = now('rlmove7.a')
    i = t.index('\n_RLItemCode\n') + 1
    j = t.index('\n;\n;\t* * * * * * *', i)
    rows = re.findall(r'^\tdc\.w\t[^;\n]*; ([^\n]+)$', t[i:j], flags=re.M)
    missing = set(ITEMS) - set(rows)
    assert not missing, missing
    table = '_RLItemSounds\n' + ''.join(f'\tdc.b\t{EFFECT[ITEMS.get(r, "Ammo")]}\t\t\t\t; {r}\n' for r in rows)
    t = t[:j] + '\n;\n' + table + ('\tdc.b\t0\n' if len(rows) % 2 else '') + t[j:]
    t = once(t, '\tmove\tr3,#itemup_eff\t\t\t; Make Item SoundEffect\n', '''\tmove	r0,#^_RLItemCode		; Make the Item's SoundEffect
	romb
	move	r0,(<MVType)
	move	r1,#<_RLItemSounds
;	from	r0
	to	r14
	add	r1
	to	r3
	getb
''')
    save('rlmove7.a', t)

    t = src('rlplayer2.a')
    save('rlplayer2.a', once(t, '#pldeth_eff', f'#{EFFECT["Dead"]}'))
    t = now('rlweapons3.a')
    for label, name in (('_RLFireChainGun\n', 'Gatling'), ('_RLFireShotGun\n', 'MachineGun')):
        i = t.index('\n' + label) + 1
        j = t.index('#pistol_eff', i)
        assert j - i < 700, label
        t = t[:j] + f'#{EFFECT[name]}' + t[j + len('#pistol_eff'):]
    # the knife whooshes even if it hits nobody
    t = once(t, '\tsub\trSoundEffect\n\tbne\t_RLFG9000\t\t\t; No, ChainSaw\n', '\tsub\trSoundEffect\n\tbra\t_RLFG9000\t\t\t; Always heard\n')
    save('rlweapons3.a', t)
    t = now('rlweapons2.a')
    save('rlweapons2.a', once(t, '#pistol_eff\t\t\t; Make Pistol SoundEffect', f'#{EFFECT["Gatling"]}\t\t\t\t; Make Gatling SoundEffect'))


WAVE_FIRST = 10                         # 'Dead' is the first streamed sound (see audio)

if __name__ == '__main__':
    audio()
    engine()
