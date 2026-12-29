"""Wolfenstein's songs: the DOS game's AdLib music (AUDIOT) for the engine's music driver.

Every AdLib instrument of a song becomes a sample made with the chip model: the first moments of its sound, then a loop
of one single wave, both at even loudness. How the loudness moves (the chip's envelope) goes into the driver's envelope
tables, one per usual note length, so the sound also fades as it did. Run after wolf_play.py and before wolf_sfx.py.
"""
import collections
import concurrent.futures
import math
import os
import struct
import sys

import numpy as np
from scipy.signal import resample_poly

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'heretic')]
import heretic_mus_to_snes as hm  # noqa: E402
import snes_music as sm  # noqa: E402
import wolf_audio as A  # noqa: E402
import wolf_data as W  # noqa: E402
from wolf_engine import FX, save  # noqa: E402
from wolf_play import now  # noqa: E402

FORK_MUSIC = os.path.join(W.ROOT, 'DOOM-FX-master/DOOM-FX-master_community_fork/HD2/REALITY2/DATA/MUSIC')
MUSIC = os.path.join(FX, 'HD2/REALITY2/DATA/MUSIC')

# the DOS game's song for each floor (1-8, boss, secret floor)
EPISODES = [
    ['GETTHEM', 'SEARCHN', 'POW', 'SUSPENSE'] * 2 + ['WARMARCH', 'CORNER'],
    ['NAZI_OMI', 'PREGNANT', 'GOINGAFT', 'HEADACHE', 'NAZI_OMI', 'PREGNANT', 'HEADACHE', 'GOINGAFT', 'WARMARCH', 'DUNGEON'],
    ['INTROCW3', 'NAZI_RAP', 'TWELFTH', 'ZEROHOUR'] * 2 + ['ULTIMATE', 'PACMAN'],
]
if W.NOCTURNAL:                                         # the same songs again, but for the last floor's
    EPISODES[2][9] = 'FUNKYOU'
TITLE, BETWEEN = 'NAZI_NOR', 'ENDLEVEL'                 # modules 2 and 3 are fixed in the engine
VICTORY, STORY_MODULE = 'URAHERO', 20                   # ... and 20 is the story screens'
OTHERS = ['WONDERIN', 'ROSTER']                         # menu, high scores
if W.SPEAR:                                             # by floor, 1-21
    EPISODES = [['XTIPTOE', 'XFUNKIE', 'XDEATH', 'XGETYOU', 'ULTIMATE', 'DUNGEON', 'GOINGAFT', 'POW', 'TWELFTH', 'ULTIMATE', 'NAZI_OMI',
                 'GETTHEM', 'SUSPENSE', 'SEARCHN', 'ZEROHOUR', 'ULTIMATE', 'XPUTIT', 'ULTIMATE', 'XJAZNAZI', 'XFUNKIE', 'XEVIL']]
    TITLE, VICTORY, OTHERS = 'XTOWER2', 'XTHEEND', ['WONDERIN', 'XAWARD']
ORDER = list(dict.fromkeys([TITLE, BETWEEN] + sum(EPISODES, []) + OTHERS))
ORDER.insert(STORY_MODULE - 2, VICTORY)
MODULE = {name: 2 + i for i, name in enumerate(ORDER)}
SOUND_MODULES = range(2 + len(ORDER), 48)               # what is left holds the streamed sounds (wolf_sfx)
VOICES = 7
OPS = [0, 1, 2, 8, 9, 10, 16, 17, 18]                   # channel -> its first operator
BSNS, WAVES, ENVS = range(54, 99), range(45, 69), range(9, 58)
SLOT = .02                                              # seconds, one step of the driver's envelopes
MOST = 14                                               # instruments in a song
LENGTHS = 3                                             # envelopes per instrument
DRIVER_HZ = 4000                                        # sample rate the driver plays at tuning 0, note 45
LOUD = 32.0                                             # a song's loudness (volume()): that of the Doom II cartridge's songs


def song_number(name):
    return min(MODULE[name] - 2, 18)


def notes(ev, end):
    """-> [dict(t0, t1 (1/700 s), ch, patch, f, block, note, tl)]"""
    R, on, out = [0] * 256, {}, []
    for t, r, v in ev:
        old, R[r] = R[r], v
        if 0xB0 <= r <= 0xB8:
            c = r - 0xB0
            if not v & 0x20 or not old & 0x20:
                if c in on:
                    on.pop(c)['t1'] = t
            f, b = R[0xA0 + c] | (v & 3) << 8, v >> 2 & 7
            if v & 0x20 and not old & 0x20 and f:
                o = OPS[c]
                p = (*(R[k + o] for k in (0x20, 0x40, 0x60, 0x80, 0xE0)), R[0x23 + o], R[0x43 + o] & 0xC0,
                     *(R[k + o] for k in (0x63, 0x83, 0xE3)), R[0xC0 + c] & 15)
                n = dict(t0=t, t1=end, ch=c, patch=p, f=f, block=b, tl=R[0x43 + o] & 63,
                         note=round(69 + 12 * math.log2(f * 2.0 ** (b - 20) * A.CHIP_HZ / 440)))
                on[c] = n
                out.append(n)
    return [n for n in out if n['t1'] > n['t0']]


def operators(p):
    return A.Operator(*p[:5]), A.Operator(*p[5:10])


def loudness(p, f, block, held, tl=0):
    """-> (amplitude every 1/1000 s, held for so many seconds and then let go; the modulator's alone)"""
    hz = 1000
    keys = [(max(1, round(held * hz)), f, block, True), (4 * hz, f, block, False)]
    a = []
    for op in operators(p):
        db = op.envelope(keys, hz) + op.level(f, block)
        a.append(np.where(db < 90, 10 ** (-db / 20), 0))
    mod, car = a[0], a[1] * 10 ** (-tl * .75 / 20)
    return (np.sqrt((mod ** 2 + car ** 2) / 2) if p[10] & 1 else car), mod


def tone(p, f, block, hz, n, still):
    """n samples at even loudness; after 'still' samples the timbre stays as it is"""
    amp, mod = loudness(p, f, block, n / hz + 1)
    t = np.minimum(np.arange(n), still) / hz * 1000
    level = lambda a: np.interp(t, np.arange(len(a)), a)  # noqa: E731
    ops = operators(p)
    m0 = level(mod)
    base = f * 2.0 ** (block - 20) * A.CHIP_HZ
    ph = [np.arange(n) * base * op.mult / hz % 1 for op in ops]
    fb = p[10] >> 1 & 7
    if fb and m0.any():
        gain, w = 2.0 ** (fb - 8) * 2, ops[0].wave
        a, q0 = m0.tolist(), ph[0].tolist()
        m, x, y, two = np.empty(n), 0.0, 0.0, 2 * math.pi
        for i in range(n):
            q = q0[i] + gain * (x + y)
            s = math.sin(two * q)
            if w:
                s = max(s, 0) if w == 1 else abs(s) if w == 2 or q % .5 < .25 else 0
            x, y = y, s * a[i]
            m[i] = y
    else:
        m = m0 * A._wave(ops[0].wave, ph[0])
    if p[10] & 1:
        car = loudness(p[:10] + (0,), f, block, n / hz + 1)[0]
        e = np.maximum(level(amp), 1e-6)
        return (m + level(car) * A._wave(ops[1].wave, ph[1])) / 2 / e
    return A._wave(ops[1].wave, ph[1] + 4 * m)


class Instrument:
    """One patch in one song -> sample + envelopes"""

    def __init__(self, p, ns):
        self.p, self.ns = p, ns
        by = sorted(ns, key=lambda n: n['note'])
        ref = self.ref = by[len(by) // 2]
        self.f, self.block = ref['f'], ref['block']
        base = self.f * 2.0 ** (self.block - 20) * A.CHIP_HZ
        top = base * 2 ** ((by[-1]['note'] - ref['note']) / 12)
        g = math.gcd(*(round(2 * op.mult) for op in operators(p))) / 2      # the wave repeats at g times the note's pitch
        self.wave_hz = base * g
        # how long until the timbre is settled
        held = sorted(n['t1'] - n['t0'] for n in ns)
        self.longest = held[int(len(held) * .9)] / A.SONG_HZ
        _, mod = loudness(p, self.f, self.block, 4)
        rest = mod[3900]
        k = np.nonzero(np.abs(mod[:3900] - rest) > .12 * max(mod.max(), 1e-9))[0]
        self.settle = min((k[-1] + 1) / 1000 if len(k) and mod.any() else 0, self.longest, 1.0)
        # wave length: every overtone that matters
        over = max(4, round(50000 / (self.wave_hz * 64)))
        N = 64 * over
        hz = N * self.wave_hz
        self.noise, need = False, 1
        for at in (0, self.settle):
            x = tone(p, self.f, self.block, hz, round(at * hz) + 6 * N, round(at * hz))[-5 * N:]
            a, b = x[:2 * N], x[2 * N:4 * N]
            if np.sum((a - b) ** 2) > .1 * np.sum(a ** 2):
                self.noise = True
            s = np.abs(np.fft.rfft(x[-N:])) ** 2
            need = max(need, int(np.searchsorted(np.cumsum(s), .999 * s.sum())))
        limit = 126000 / (top * g)
        self.N = next((n for n in range(32, 4096, 16) if n >= 2.2 * need), 4096)
        while self.N > 16 and (self.N > limit or self.N * self.wave_hz > (24000 if self.N > 32 else 48000)):
            self.N -= 16
        self.rate = self.N * self.wave_hz
        self.lead = 0 if self.noise else self.settle
        self.shift = 0
        self.noise_room = 4096
        self.made = None, None
        while by[0]['note'] + self.shift < 32:
            self.shift += 12
        self.gain = float(max(loudness(p, self.f, self.block, h / A.SONG_HZ)[0].max() for h in (held[0], held[-1])))

    def periods(self):
        return math.ceil(self.lead * self.wave_hz)

    def size(self):
        if self.noise:
            return 3 + 9 * self.noise_len() // 16
        return 3 + 9 * (self.periods() + 1) * self.N // 16

    def noise_len(self):
        return max(1, self.noise_room // self.N) * self.N

    def sample(self):
        """-> (tuning word + mode + BRR, loop offset)"""
        over = max(2, round(50000 / self.rate))
        hz = over * self.rate
        N = self.N * over
        lead = self.periods()
        if self.noise:
            L = self.noise_len() * over
            x = tone(self.p, self.f, self.block, hz, 2 * L, 0)[L // 2:L // 2 + L]
            body, loop = np.zeros(0), x
        else:
            x = tone(self.p, self.f, self.block, hz, (lead + 24) * N, lead * N)
            loop = x[-N:]
            body = np.concatenate([x[:lead * N], np.tile(loop, 4)])
        s = np.fft.rfft(loop)[:len(loop) // over // 2 + 1]
        s[0] = 0
        s[-1] = 0
        cycle = np.fft.irfft(s, len(loop) // over) / over
        out = cycle
        if len(body):
            out = np.concatenate([resample_poly(body, 1, over)[:lead * self.N], cycle])
            out[:lead * self.N] -= loop.mean()
        self.peak = float(np.abs(out).max())
        brr = sm.brr_encode([int(round(v)) for v in out / self.peak * 15000], lead * self.N // 16)
        tune = round(240 * math.log2(self.rate / DRIVER_HZ)) - (20 * (self.ref['note'] + self.shift) - 900)
        return struct.pack('<hB', tune, 0x60) + brr, 9 * (lead * self.N // 16)

    def envelopes(self):
        """-> [(note length in seconds, envelope bytes)]; a note takes the nearest length"""
        free, _ = loudness(self.p, self.f, self.block, 4)
        free = free / self.gain
        end = next((i for i in range(3990) if np.all(np.abs(free[i:3990] - free[i]) < .02)), 3990) / 1000 + SLOT   # nothing moves after this
        held = np.array([min((n['t1'] - n['t0']) / A.SONG_HZ, end) for n in self.ns])
        lens = np.unique(np.round(held / SLOT))
        curve = {k: self.table(k * SLOT) for k in lens}
        cost = np.array([[abs(math.log((a + 1) / (b + 1))) for b in lens] for a in lens])
        n = np.array([np.sum(np.round(held / SLOT) == a) for a in lens])
        pick = []
        while len(pick) < min(LENGTHS, len(lens)):
            now_ = np.min(cost[:, pick], axis=1) if pick else np.full(len(lens), 9.)
            gain = [np.sum(n * np.minimum(now_, cost[:, j])) for j in range(len(lens))]
            j = int(np.argmin(gain))
            if pick and np.sum(n * now_) / n.sum() < .08:
                break
            pick.append(j)
        self.end = end
        return [(lens[j] * SLOT, curve[lens[j]]) for j in sorted(pick)]

    def table(self, held):
        held = max(held, SLOT)
        a, _ = loudness(self.p, self.f, self.block, held)
        a = a / self.gain
        total = (np.nonzero(a > .02)[0][-1] + 1) / 1000 if (a > .02).any() else SLOT
        for ticks in (1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 25):
            hold = max(1, round(held / SLOT / ticks))
            if max(total, held) / SLOT / ticks <= 34:
                break
        step = ticks * SLOT * 1000
        end = max(hold + 1, math.ceil(total * 1000 / step))
        v = [a[min(len(a) - 1, round((k + (.5 if ticks < 3 else 0)) * step))] for k in range(end)]
        v = [min(124, round(124 * x)) for x in v] + [0]
        return bytes([hold, hold, 1, ticks, int(ticks > 2), len(v), 1, 0]) + bytes(v)


class Set:
    """The song's instruments in the form heretic_mus_to_snes.layout wants"""

    def __init__(self, instruments):
        self.bsn, self.wave, self.env, self.of = {}, {}, {}, {}
        bsns, envs = iter(BSNS), iter(ENVS)
        for w, x in zip(WAVES, instruments):
            key = x.lead, x.noise_room
            if x.made[0] != key:
                x.made = key, x.sample()
            self.wave[w] = x.made[1]
            for secs, table in x.envs:
                b, e = next(bsns), next(envs)
                self.env[b] = (('ampenv', e), table)
                self.bsn[b] = bytes([1, e, w, 0, 0x32, 0])
                self.of.setdefault(id(x), []).append((secs, b))

    def pick(self, x, secs):
        return min(self.of[id(x)], key=lambda q: abs(math.log((q[0] + SLOT) / (min(secs, x.end) + SLOT))))[1]

    def env_of(self, b):
        return [self.env[b]]


def pace(ns):
    """The song's beat (some were played by hand) -> (tempo byte, ticks a second, first tick, average error in ms)"""
    t = np.array([n['t0'] for n in ns]) / A.SONG_HZ
    r = np.arange(4, 14, .02 / t[-1])
    c = np.concatenate([np.exp(2j * np.pi * np.outer(q, t)).mean(1) for q in np.array_split(r, 40)])
    beat = r[np.argmax(np.abs(c))]
    rate = beat * (50 // beat)
    off = np.angle(np.exp(2j * np.pi * rate * t).mean()) / (2 * np.pi)
    return round(rate * 256 / 50) & 255, rate, off, np.abs((t * rate - off + .5) % 1 - .5).mean() / rate * 1000


def track(tr, length, tempo, first, scale):
    out = bytearray([0xE5, 5, 0, (1 << VOICES) - 1, 0xF3, 140])
    if first:
        out += bytes([0xFA, tempo, 0xE9, 0xF8])
    t, cur, st = 0, None, [None, None]
    for i, e in enumerate(tr):
        after = tr[i + 1]['t0'] if i + 1 < len(tr) else length
        if e['t0'] > t:
            hm.emit_rest(out, e['t0'] - t)
        if e['bsn'] != st[0]:
            out += bytes([0xF5, e['bsn']])
        vol = max(1, min(127, round(e['level'] * scale)))
        if vol != st[1]:
            out += bytes([0xF2, vol])
        st = [e['bsn'], vol]
        end = after if after - e['t1'] <= 1 else e['t1']
        cur = hm.emit_note(out, cur, e['pitch'], end - e['t0'])
        t = end
    hm.emit_rest(out, length - t)
    return bytes(out) + b'\xf9'


def convert(n):
    name, ev, end = A.song(n)
    ns = notes(ev, end)
    alone = {x['patch'] for x in ns}
    for step in range(2, 16):                               # a sound that brightens little by little: in bigger steps
        if len({x['patch'] for x in ns}) <= MOST:
            break
        for x in ns:
            p = x['patch']
            if sum(q[:1] + q[2:] == p[:1] + p[2:] for q in alone) > 4:
                x['patch'] = (p[0], p[1] & 0xC0 | (p[1] & 63) // step * step, *p[2:])
    groups = collections.OrderedDict()
    for x in ns:
        groups.setdefault(x['patch'], []).append(x)
    ins = {p: Instrument(p, q) for p, q in groups.items()}
    for x in ins.values():
        x.envs = x.envelopes()
    tempo, rate, off, err = pace(ns)
    q = lambda t: max(0, round(t / A.SONG_HZ * rate - off))  # noqa: E731
    length = q(end)
    room = hm.SONG_HI - hm.SONG_LO
    scale = None
    while True:
        S = Set(ins.values())
        busy, last, lost = [], None, 0
        for x in ns:
            i = ins[x['patch']]
            t0, t1 = q(x['t0']), max(q(x['t0']) + 1, q(x['t1']))
            busy.append(dict(t0=t0, t1=min(t1, length), ch=x['ch'], bsn=S.pick(i, (x['t1'] - x['t0']) / A.SONG_HZ), pitch=x['note'] + i.shift,
                             level=i.gain * i.peak * 10 ** (-x['tl'] * .75 / 20), secs=(x['t1'] - x['t0']) / A.SONG_HZ))
        busy = [e for e in busy if e['t0'] < length]
        loud = np.sort([e['level'] for e in busy])
        if scale is None:
            scale = first = 60 / loud[-1]
        tracks = hm.lanes(busy)
        mel = [track(tr, length, tempo, k == 0, scale) for k, tr in enumerate(tracks)]
        ph = hm.compress(mel)
        mod = dict(name=name, song=song_number(name) if name in MODULE else 0, tracks=tracks, melodies=mel, phrased=ph,
                   mel_sizes=[hm.phrased_size(p) for p in ph['parts']], used=sorted(S.bsn), length=length)
        lay = hm.layout(mod, S)
        if lay['ok']:
            if scale != first:
                break
            ram = bytearray(0x10000)                            # measure it and set the level; the loudest twentieth may top out
            for at, data in hm.module_groups(lay):
                data = b''.join(data)
                ram[at:at + len(data)] = data
            for k, v in dict(ampenv=hm.AMP_TABLE, bsn=hm.BSN_TABLE, song=hm.SONG_TABLE).items():
                struct.pack_into('<H', ram, sm.ARRAYBASE + sm.ARRAYS[k], v)
            scale = min(first * LOUD / volume(ram, mod['song']), 127 / loud[int(len(loud) * .95)])
            continue
        # too big: shorten the longest leads
        over = lay['over'] + 40
        while over > 0:
            x = max((x for x in ins.values() if x.lead > 0 or x.noise and x.noise_room > 1024), key=lambda x: x.size(), default=None)
            if x is None:
                raise SystemExit(f'{name} does not fit: {lay["over"]} bytes over')
            was = x.size()
            x.noise_room = x.noise_room * 7 // 8
            x.lead = 0 if x.periods() <= 1 else (x.periods() - max(1, x.periods() // 12)) / x.wave_hz
            over -= was - x.size()
    mod['layout'] = lay
    top = max(e['level'] * scale for e in busy)
    poly = max(sum(1 for e in busy if e['t0'] <= t < e['t1']) for t in {e['t0'] for e in busy})
    mod['report'] = (f'{name:9} {end / A.SONG_HZ:4.0f} s {len(ns):5} notes {len(ins):2} instruments {len(S.bsn):2} envelopes {len(tracks)} tracks '
                     f'(most at once {poly}) {rate:5.2f} ticks/s, {err:.1f} ms off; samples {lay["wave_bytes"]:5} melody {sum(mod["mel_sizes"]):5} '
                     f'(of {lay["mel_raw"]}) top ${lay["top"]:04X}/{room + hm.SONG_LO:04X} loudest {top:.0f}')
    mod['detail'] = '\n'.join(
        f'    note {x.ref["note"]:3} {len(x.ns):4}x {"noise" if x.noise else "tone "} wave {x.N:4} at {x.rate:6.0f} Hz, lead {x.lead:.2f} of {x.settle:.2f} s, '
        f'{x.size():5} bytes, gain {x.gain:.2f} peak {x.peak:.2f}, lengths {[round(s, 2) for s, _ in x.envs]} settled after {x.end:.2f} s' for x in ins.values())
    return name, mod


def volume(ram, number):
    """A song's loudness: every note's level and envelope with its wave's strength, over the song's time"""
    power, ticks = 0, 1
    for at in sm.song(ram, number):
        flat = hm.flatten(ram, at)
        d = sm.disasm(bytearray(flat) + bytes(0x10000 - len(flat)), 0, 100000)
        ticks = max(ticks, hm.track_ticks(d))
        vol, vel, b, cache = 127, 255, None, {}
        for _, op, a in d:
            if op == 'absoex':
                vol = a[0]
            elif op == 'velocity':
                vel = a[0]
            elif op == 'sound':
                b = a[0]
            elif op in ('note', 'rel', 'absnote') and b is not None:
                if b not in cache:
                    st = ram[sm.item(ram, 'bsn', b):][:6]
                    env = np.full(400, 127.)
                    if st[0] & 1:
                        e = sm.item(ram, 'ampenv', st[1])
                        tab = [ram[e + 8 + min(k, ram[e + 5] - 1, ram[e + 1])] for k in range(ram[e + 5])]
                        env = np.repeat(np.array(tab + [tab[-1]] * 400, float), max(1, ram[e + 3]))[:400]
                    s = sm.w16(ram, sm.SOURCEDIR + 4 * st[2])
                    k = s
                    while not ram[k] & 1:
                        k += 9
                    x = np.array(sm.brr_decode(bytes(ram[s:k + 9])), float)
                    cache[b] = np.cumsum(env ** 2) / 127 ** 2 * np.mean(x ** 2) / 16384 ** 2
                n = min(a[-1], 100)
                power += (vol * vel / 256) ** 2 * cache[b][n - 1]
    return math.sqrt(power / ticks)


def floor_song(label):
    """'EPISODE 1 FLOOR 4' or 'FLOOR 4' -> song name"""
    if W.SPEAR:
        return EPISODES[0][int(label.split()[1]) - 1]
    _, e, _, f = label.split()
    return EPISODES[int(e) - 1 - W.FIRST][int(f) - 1]


def main():
    index = {A.song(n)[0]: n for n in range(24 if W.SPEAR else 27)}
    want = [index[n] for n in ORDER]
    with concurrent.futures.ProcessPoolExecutor(max(1, min(len(want), (os.cpu_count() or 2) - 2))) as ex:
        built = dict(ex.map(convert, want))
    doom = sm.Blob.load(FORK_MUSIC)
    mods = {MODULE[n]: hm.module_groups(built[n]['layout']) for n in ORDER}
    for m in SOUND_MODULES:
        mods[m] = [(0xB807, [b'\0' * 32])]                       # wolf_sfx fills these
    files = hm.repack(doom, mods, {})
    new = sm.Blob(files)
    for n in ORDER:                                             # play every module back: same notes, all tracks in step
        ram, _ = new.apu_image(MODULE[n])
        trs = sm.song(ram, song_number(n))
        assert len(trs) == len(built[n]['melodies']), n
        for t, mel in zip(trs, built[n]['melodies']):
            flat = hm.flatten(ram, t)
            assert flat == mel, n
            d = sm.disasm(bytearray(flat) + bytes(0x10000 - len(flat)), 0, 100000)
            assert d[-1][1] == 'loop' and hm.track_ticks(d) == built[n]['length'], n
    for k, v in files.items():
        open(os.path.join(MUSIC, k + '.songs'), 'wb').write(v)
    for n in ORDER:
        print(f'{MODULE[n]:2}', built[n]['report'])
        print(built[n]['detail'])
    print('all songs', len(files['MUSIC_C']) - sum(len(c) for c in [doom.C[:0]]), 'bytes with Doom\'s resident part')

    t = now('rllevels.a')
    i = t.index('\nEMSONGTable\n') + 1
    j = t.index('\n;\n', i)
    names = [x.strip().strip('"') for x in t[t.index('\nEMNames\n'):].split('dc.b\t')[1:]]
    names = [x.split('"')[0] for x in names[:30]]
    names += [''] * (30 - len(names))
    rows = []
    for s in range(30):
        n = floor_song(names[s]) if 'FLOOR' in names[s] else ORDER[2]
        rows.append(f'\tdc.w\t(({MODULE[n]}<<8)|{song_number(n)})\t\t\t; {names[s]}: {n}\n')
    save('rllevels.a', t[:i] + 'EMSONGTable\n' + ''.join(rows).rstrip('\n') + t[j:])
    print(''.join(rows))


if __name__ == '__main__':
    main()
