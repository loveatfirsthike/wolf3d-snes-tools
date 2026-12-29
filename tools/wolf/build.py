#!/usr/bin/env python3
"""Build the Wolfenstein FX cartridge from your own files, from start to finish (about two minutes). Run from the
folder that holds tools/:

  py tools/wolf/build.py                 -> build/WolfensteinFX.sfc
  py tools/wolf/build.py -o my.sfc
  py tools/wolf/build.py --game nocturnal     -> the Nocturnal Missions, episodes 4 to 6
  py tools/wolf/build.py --game spear         -> Spear of Destiny (all 21 floors)
  py tools/wolf/build.py --classic       -> the DOS game's own walls and doors, even if DOOM2.WAD is there
"""
import argparse
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'amirun'))
import amiga  # noqa: E402

FORK = 'DOOM-FX-master/DOOM-FX-master_community_fork'
SKY_TOP = 'HD2/DOOM/1.666/IFF/WALLS/_SKY1.top'


class StepError(Exception):
    pass


def build(ep, rom=None, say=print, fresh=False, edits='art_edits', classic=False, game='original'):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith('PYTHON')}
    env.update(D2_EPISODE=str(ep), PYTHONDONTWRITEBYTECODE='1', PYTHONIOENCODING='utf-8', PYTHONHASHSEED='0')   # same ROM every time
    if classic:
        env['WOLF_CLASSIC'] = '1'
    env['WOLF_GAME'] = os.environ['WOLF_GAME'] = game
    os.makedirs('build/doom2', exist_ok=True)
    log = open(f'build/doom2/build_e{ep}.log', 'w', encoding='utf-8')

    def py(script, *args):
        t = time.time()
        p = subprocess.run([sys.executable, '-P', '-s', f'tools/{script}', *args], env=env, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        out = p.stdout.decode('utf-8', 'replace').replace('\r', '')
        log.write(f'> {script} {" ".join(args)}  ({time.time() - t:.1f} s)\n{out}\n')
        log.flush()
        if p.returncode:
            raise StepError(f'{script} stopped:\n{out[-2000:]}')
        return out

    if ep != 1:
        say('Reading the PlayStation maps')
        py('doom2/doom2_psx.py', 'build', '--episode', str(ep))
    cfg = dict(l.split('=', 1) for l in py('doom2/doom2_cart.py', 'env').split(';') if '=' in l)
    cfg = {k.strip(): v.strip().strip('"\'') for k, v in cfg.items()}
    fx, wad, slots = cfg['FX'], cfg['WAD'], cfg['SLOTS'].split()
    rom = rom or 'build/WolfensteinFX.sfc'
    if fresh and os.path.isdir(fx):
        shutil.rmtree(fx)
    say('Setting up the engine')
    if not os.path.isdir(fx):                                   # first time: the engine's general patches
        env['D2_BASE'] = '1'
        sys.path.insert(0, HERE)
        from wolf_data import BASE
        py('wolf/wolf_base.py')
        try:
            py('doom2/doom2_cart.py', 'tree')
            py('doom2/doom2_intermission.py', BASE, '--fx', fx, '--patch-asm')
            py('doom2/doom2_engine.py', '--fx', fx)
            py('doom2/doom2_cheats.py', '--fx', fx, '--patch-asm')
            py('doom2/doom2_title.py', BASE, '--fx', fx, '--fork', FORK, '--text', '')
            py('doom2/doom2_music.py', BASE, '--out', 'build/doom2/music_e1', '--install', fx)
            py('doom2/doom2_sfx.py', BASE, '--install', fx)
        except StepError:
            shutil.rmtree(fx, ignore_errors=True)               # or the next run would take it for a finished one
            raise
        del env['D2_BASE']
    py('doom2/doom2_cart.py', 'jobs')
    py('wolf/wolf_slots.py')
    source = f'{fx}/HD/source'                                  # the engine as it was before our changes
    for n in os.listdir(source):
        if n.endswith('.doom2'):
            shutil.copyfile(f'{source}/{n}', f'{source}/{n[:-6]}')
    f = ('--fx', fx)
    py('doom2/doom2_cheats.py', *f, '--patch-asm')
    say('Reading the Wolfenstein files')
    py('wolf/wolf_base.py')
    say(py('wolf/wolf_wad.py').strip().split('\n')[-1].split(': ')[-1])
    py('wolf/wolf_hud.py')
    say('Walls, monsters and items')
    py('doom2/doom2_art.py', wad, *f, '--fork', FORK)
    os.remove(os.path.join(fx, SKY_TOP))      # no sky in Wolfenstein: one colour, packed to 128 bytes
    py('doom2/doom2_ssg.py', wad, *f, '--fork', FORK)
    py('doom2/doom2_cast.py', *f, '--edits', f'{edits}/D3')
    py('wolf/wolf_engine.py')
    py('wolf/wolf_play.py')
    say('Music and sounds')
    py('wolf/wolf_music.py')
    py('wolf/wolf_sfx.py')
    py('wolf/wolf_doors.py', 'engine')
    py('wolf/wolf_cam.py')
    py('wolf/wolf_back.py')
    py('wolf/wolf_both.py', 'engine')
    say('Title, menus and texts')
    py('wolf/wolf_screens.py')
    say('Levels')
    py('doom2/doom2_levels.py', wad, *f)
    say('Packing the pictures')
    py('doom2/mkwall.py', *f, 'both', '--edits', f'{edits}/D{ep}')
    m = amiga.Amiga(fx, f'build/doom2/amiga_e{ep}.log')
    say('Converting the levels')
    m.art(slots)
    py('wolf/wolf_pause.py')
    if ep == 3:                                                 # the cast call's background
        for n in ('CastBG.def.0', 'CastBG.def.1', 'CastMap'):
            m.run('XC', '-v', f'-iRLDATA:ART/{n}', f'-oRLDATA:COMP/{n}')
    py('doom2/doom2_check.py')
    py('doom2/doom2_textab.py', *f)
    py('wolf/wolf_doors.py', 'levels', *slots)
    skip = set(slots) | {'E2M2', 'E2M5', 'E2M7', 'E3M5'}        # disabled slots hold stale files
    retail = sorted(d for d in os.listdir(f'{fx}/HD2/REALITY2/LEVELS')
                    if d not in skip and os.path.isfile(f'{fx}/HD2/REALITY2/LEVELS/{d}/OBJECTS'))      # (our own slots are empty when unused)
    py('doom2/doom2_objfix.py', *f, '--shift-only', *retail)
    py('doom2/doom2_tight.py', *f)
    if game != 'original':                                      # (their floors are bigger)
        py('wolf/wolf_tight.py', *slots)
    say('Putting the cartridge together')
    m.cut()
    m.sounds()
    sys.path.insert(0, os.path.join(HERE))
    import wolf_both
    say(wolf_both.link(m))
    shutil.copyfile(f'{fx}/HD/compbi/RL5934.sfc', rom)
    return rom


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('episode', type=int, nargs='?', default=1, choices=(1,), help='always 1')
    ap.add_argument('-o', '--rom')
    ap.add_argument('--fresh', action='store_true', help='start from an untouched copy of the DOOM-FX fork')
    ap.add_argument('--edits', default='art_edits', help='folder with the pictures saved by the art editor')
    ap.add_argument('--classic', action='store_true', help="the DOS game's walls and doors, without Doom II's")
    ap.add_argument('--game', default='original', choices=('original', 'nocturnal', 'spear'), help='which cartridge: episodes 1-3, 4-6 or Spear of Destiny')
    a = ap.parse_args()
    t = time.time()

    def say(s):
        print(f'[{time.time() - t:5.0f} s] {s}', flush=True)
    try:
        say('Done: ' + build(a.episode, a.rom, say, a.fresh, a.edits, a.classic, a.game))
    except (StepError, amiga.ToolError) as e:
        sys.exit(f'== {e}')


if __name__ == '__main__':
    main()
