"""Three more level slots (E4M1-E4M3) in the engine: Doom-FX has 27, the Original Missions have 30 floors.

Works on the engine as it was before our other changes (the '.doom2' copies, where they exist), so it runs first."""
import os
import re
import sys

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
from wolf_engine import FX, SOURCE  # noqa: E402

NEW = ('E4M1', 'E4M2', 'E4M3')


def files(name):
    p = os.path.join(SOURCE, name)
    return [f for f in (p, p + '.doom2') if os.path.exists(f)]


def edit(name, fn):
    for f in files(name):
        raw = open(f, 'rb').read().decode('latin-1')
        t = raw.replace('\r\n', '\n')
        if NEW[0] in t or NEW[0].lower()[:2] + 'my' in t:
            continue
        t = fn(t)
        open(f, 'wb').write((t.replace('\n', '\r\n') if '\r\n' in raw else t).encode('latin-1'))


def tables(t):
    rows = re.compile(r'^\tdc\.[w4]\t[^\n]*E3M9[^\n]*\n', re.M)
    t, n = rows.subn(lambda m: m.group(0) + ''.join(m.group(0).replace('E3M9', s) for s in NEW), t)
    assert n == 21, n
    return t


def switches(t):
    t, n = re.subn(r'^useE3M9\t[^\n]*\n', lambda m: m.group(0) + ''.join(m.group(0).replace('E3M9', s) for s in NEW), t, flags=re.M)
    assert n == 2, n
    return t


if __name__ == '__main__':
    edit('rllevels.a', tables)
    edit('rage.i', switches)
    edit('smakefile', lambda t: t.replace('RLOBJ:e3my.o ', 'RLOBJ:e3my.o RLOBJ:e4my.o ').replace('e2my.o e3my.o \\', 'e2my.o e3my.o e4my.o \\'))
    t = open(os.path.join(SOURCE, 'e3my.a'), 'rb').read().decode('latin-1')
    i = t.index('\tEXMYMAC')
    open(os.path.join(SOURCE, 'e4my.a'), 'wb').write((t[:i].replace('EPISODE 3', 'EPISODE 4') + ''.join(f'\tEXMYMAC\t{s}\n' for s in NEW)).encode('latin-1'))
    for s in NEW:
        os.makedirs(os.path.join(FX, 'HD2', 'REALITY2', 'LEVELS', s), exist_ok=True)
    print('level slots: 30')
