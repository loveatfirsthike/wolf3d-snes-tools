"""The DOS game's sound: digital effects (VSWAP), AdLib effects and songs (AUDIOT), and a small model of the AdLib's
YM3812 chip that turns AdLib effects and song instruments into samples."""
import math
import os
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
import wolf_data as W  # noqa: E402

DIGI_HZ = 7042
CHIP_HZ = 49716
TICK_HZ = 140                                   # AdLib effects: one frequency each 1/140 s
ADLIB, SONGS, N_SOUNDS = 87, 261, 87            # AUDIOT: 87 PC speaker, 87 AdLib, 87 empty, 27 songs
SONG_HZ = 700


def _file(name):
    return open(os.path.join(W.DOS, name), 'rb').read()


def digi(n):
    """Digital sound n -> samples, -128 to 127, DIGI_HZ"""
    v = _file('VSWAP.WL6')
    pages, _, first = struct.unpack_from('<3H', v)
    off = struct.unpack_from(f'<{pages}I', v, 6)
    size = struct.unpack_from(f'<{pages}H', v, 6 + 4 * pages)
    start, length = struct.unpack_from('<2H', v, off[pages - 1] + 4 * n)
    out = b''
    p = first + start
    while len(out) < length:
        out += v[off[p]:off[p] + size[p]]
        p += 1
    return np.frombuffer(out[:length], np.uint8).astype(float) - 128


def chunk(n):
    h, a = _file('AUDIOHED.WL6'), _file('AUDIOT.WL6')
    o = struct.unpack(f'<{len(h) // 4}I', h)
    return a[o[n]:o[n + 1]]


def song(n):
    """Song n -> (name, [(time in 1/700 s, register, value)], length)"""
    d = chunk(SONGS + n)
    k = struct.unpack_from('<H', d)[0]
    out, t = [], 0
    for i in range(2, 2 + k - 3, 4):
        r, v, wait = struct.unpack_from('<BBH', d, i)
        out.append((t, r, v))
        t += wait
    name = d[2 + k:]
    return name[name.index(b'\x01\0') + 2 if b'\x01\0' in name[:4] else 2:].split(b'\0')[0].decode('latin-1'), out, t


# ---- the chip ----
MULT = [.5, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 10, 12, 12, 15, 15]
KSL = [0, 24, 32, 37, 40, 43, 45, 47, 48, 50, 51, 52, 53, 54, 55, 56]        # .75 dB steps at the top octave


def _wave(kind, phase):
    s = np.sin(2 * np.pi * phase)
    if kind == 1:
        return np.maximum(s, 0)
    if kind == 2:
        return np.abs(s)
    if kind == 3:
        return np.where((phase % 0.5) < 0.25, np.abs(s), 0)
    return s


class Operator:
    """One operator: registers 20, 40, 60, 80, E0. The envelope runs in dB, sample by sample."""

    def __init__(self, r20, r40, r60, r80, re0):
        self.am, self.vib, self.hold, self.ksr = (r20 >> b & 1 for b in (7, 6, 5, 4))
        self.mult = MULT[r20 & 15]
        self.ksl, self.tl = (0, 2, 1, 4)[r40 >> 6], (r40 & 63) * .75        # (0, 3, 1.5, 6 dB an octave)
        self.ar, self.dr, self.sl, self.rr = r60 >> 4, r60 & 15, r80 >> 4, r80 & 15
        self.sus = 93 if self.sl == 15 else 3 * self.sl
        self.wave = re0 & 3

    def level(self, fnum, block):
        """Total level and key scaling in dB"""
        k = max(0, KSL[fnum >> 6] * .75 - 6 * (7 - block)) if self.ksl else 0
        return self.tl + (k * {1: .25, 2: .5, 4: 1}[self.ksl] if self.ksl else 0)

    def seconds(self, rate, fnum, block, attack=False):
        """Time for the whole 96 dB (attack: from silence to full)"""
        if not rate:
            return math.inf
        code = block << 1 | fnum >> 9
        r = min(63, 4 * rate + (code if self.ksr else code >> 2))
        if attack and r >= 60:
            return 0
        return (2.82624 if attack else 39.28064) / 2 ** ((r - 4) / 4)

    def envelope(self, keys, hz):
        """keys: [(samples, fnum, block, on)] -> attenuation in dB for every sample"""
        out, level, state = [], 96.0, 'off'
        was_on = False
        for n, fnum, block, on in keys:
            if on and not was_on:
                state = 'attack'
            elif not on and was_on:
                state = 'release'
            was_on = on
            seg = np.empty(n)
            i = 0
            while i < n:
                if state == 'attack':
                    t = self.seconds(self.ar, fnum, block, True) * hz
                    if t == math.inf:
                        seg[i:] = level
                        break
                    if t < 1:
                        level, state = 0.0, 'decay'
                        continue
                    k = math.log(512) / t                       # the chip takes off an eighth of the rest at a time
                    left = min(n - i, max(1, math.ceil(math.log(max(level, .19) / .1875) / k)))
                    seg[i:i + left] = level * np.exp(-k * np.arange(1, left + 1))
                    level = seg[i + left - 1]
                    i += left
                    if level <= .19:
                        level, state = 0.0, 'decay'
                    continue
                rate = self.dr if state == 'decay' else self.rr
                goal = self.sus if state == 'decay' else 96.0
                if state == 'sustain' and self.hold or state == 'off':
                    seg[i:] = level
                    break
                step = 96 / (self.seconds(rate, fnum, block) * hz)
                left = n - i if not step or level >= goal else min(n - i, max(1, math.ceil((goal - level) / step)))
                if level >= goal:
                    if state == 'decay':
                        state = 'sustain'
                        continue
                    seg[i:] = 96
                    level = 96.0
                    break
                seg[i:i + left] = np.minimum(level + step * np.arange(1, left + 1), goal)
                level = float(seg[i + left - 1])
                i += left
            out.append(seg)
        return np.concatenate(out)


def voice(mod, car, feed, keys, hz=CHIP_HZ):
    """One channel -> samples (full scale 1). feed: register C0; keys as in Operator.envelope"""
    amp, phase = [], []
    n = sum(k[0] for k in keys)
    t = np.arange(n) / hz
    trem = 1.0 * (0.5 - 0.5 * np.cos(2 * np.pi * 3.7 * t))
    vib = 2 ** (7 / 1200 * np.sin(2 * np.pi * 6.1 * t))
    freq = np.concatenate([np.full(k, f * 2.0 ** (b - 20) * CHIP_HZ) for k, f, b, _ in keys])
    for op in (mod, car):
        db = op.envelope(keys, hz) + np.concatenate([np.full(k, op.level(f, b)) for k, f, b, _ in keys])
        a = np.where(db < 93, 10 ** (-(db + (trem if op.am else 0)) / 20), 0)
        amp.append(a)
        phase.append(np.cumsum(freq * op.mult * (vib if op.vib else 1) / hz) % 1)
    fb = feed >> 1 & 7
    if fb and amp[0].any():
        gain = 2.0 ** (fb - 8) * 2                               # 7: the last two outputs shift the phase by up to 2 cycles
        a, p, w = amp[0].tolist(), phase[0].tolist(), mod.wave
        m, x, y, two = np.empty(n), 0.0, 0.0, 2 * math.pi
        for i in range(n):
            q = p[i] + gain * (x + y)
            s = math.sin(two * q)
            if w:
                s = max(s, 0) if w == 1 else abs(s) if w == 2 or q % .5 < .25 else 0
            x, y = y, s * a[i]
            m[i] = y
    else:
        m = amp[0] * _wave(mod.wave, phase[0])
    if feed & 1:
        return (m + amp[1] * _wave(car.wave, phase[1])) / 2
    return amp[1] * _wave(car.wave, phase[1] + 4 * m)


def adlib(n, tail=.25):
    """AdLib effect n -> samples at CHIP_HZ"""
    d = chunk(ADLIB + n)
    length = struct.unpack_from('<I', d)[0]
    i = d[6:22]
    block = d[22] & 7
    mod, car = (Operator(*(i[k + j] for j in (0, 2, 4, 6, 8))) for k in (0, 1))
    step = CHIP_HZ / TICK_HZ
    keys, at = [], 0
    low = 0
    for k, b in enumerate(d[23:23 + length]):
        end = round((k + 1) * step)
        low = b or low
        keys.append((end - at, low, block, b != 0))
        at = end
    keys.append((round(tail * CHIP_HZ), low, block, False))
    return voice(mod, car, 0, keys)


if __name__ == '__main__':
    for n in range(46):
        p = digi(n)
        e = [int(np.abs(p[i:i + 704]).max()) for i in range(0, len(p), 704)]
        print('digital', n, round(len(p) / DIGI_HZ, 2), e)
    for n in (4, 5, 6, 8, 9, 12, 20, 23, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 44, 45, 69):
        p = adlib(n)
        s = np.abs(np.fft.rfft(p * np.hanning(len(p))))
        c = np.cumsum(s ** 2) / (np.sum(s ** 2) or 1)
        print('AdLib', n, round(len(p) / CHIP_HZ, 2), 'peak', round(float(np.abs(p).max()), 2),
              'Hz 50/95 %:', [round(float(np.searchsorted(c, q) * CHIP_HZ / len(p))) for q in (.5, .95)])
