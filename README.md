# Wolfenstein FX: A PC-DOS accurate Wolfenstein 3D for the SNES, and it's build tools

Tools that turn **your own copy of Wolfenstein 3D** into one Super Nintendo cartridge for the Super FX 2 chip: the three
Original Missions, all 30 floors, secret floors included.

It runs on Randy Linden's *Reality Engine* from [DOOM-FX](https://github.com/RandalLinden/DOOM-FX), the engine behind
SNES Doom (1995). Maps are ported directly from the PC original, tile by tile; walls, enemies and scenery used from Laz
Rojas' *WolfenDoom: The Original Missions*; the status bar, guns, menus, music and sounds ported from the PC original.

> **No game is included, and none will be.** There is no ROM, WAD, map, picture, sound or story text in this
> repository, and please don't ask for them in the issues. You need your own legally obtained files.

- [CHANGES.md](CHANGES.md): improvements, changes and compromises, and why
- [CREDITS.md](CREDITS.md): the people this stands on

## What you need

Windows 10 or 11, about 1 GB of free disk space, and these files, in these places inside this folder:

| What | Where it goes |
|---|---|
| **Wolfenstein 3D**, the full DOS game (six episodes). The eight files `AUDIOHED`, `AUDIOT`, `GAMEMAPS`, `MAPHEAD`, `VGADICT`, `VGAGRAPH`, `VGAHEAD` and `VSWAP`, all ending in `.WL6` | `WOLFENSTEIN/DOS/Wolfenstein 3D/` |
| **The game's program file** (`.exe`), for its 256 colours and par times. Made with `NewWolf.exe` from the *NewWolf* source port. The DOS game's own `WOLF3D.EXE` is untested: if it is a packed one, the build stops with *no Wolfenstein palette found* | the same folder |
| **WolfenDoom: The Original Missions** by Laz Rojas: `original.wad` | `WOLFENSTEIN/original missions/` |
| **Doom II**: the original PC `DOOM2.WAD`, version 1.9. The conversion is made for it and uses its colours | `Doom II/` |
| **[SunlitSpace542's DOOM-FX fork](https://github.com/Sunlitspace542/DOOM-FX)**, commit `bc5ff3e` ([zip](https://github.com/Sunlitspace542/DOOM-FX/archive/bc5ff3e33838e7c39fb16ca82fdac4c8a8620f58.zip)) | `DOOM-FX-master/DOOM-FX-master_community_fork/` (so that `HD/`, `HD2/`, `HD3/` and `ACCESS/` are directly inside) |
| **Python 3.11 or newer**, with `py -m pip install numpy scipy pillow networkx` | |
| A C compiler, once: [MSYS2](https://www.msys2.org/) MinGW-w64 | |
| [Mesen](https://www.mesen.ca/) or another accurate emulator, to play | |

Other versions may work but are untested. The tools were made with these (MD5):

| File | MD5 |
|---|---|
| `GAMEMAPS.WL6` | `a4e73706e100dc0cadfb02d23de46481` |
| `VSWAP.WL6` | `b8ff4997461bafa5ef2a94c11f9de001` |
| `VGAGRAPH.WL6` | `8b40b5b785f898e229bf1c2f2e3ee003` |
| `AUDIOT.WL6` | `2385b488b18f8721633e5b2bdf054853` |
| `original.wad` | `7eb78c3fef37d4ccba5f1166823a9262` |
| `DOOM2.WAD` | `30e3c2d0350b67bfbf47271970b74b2f` |

## Building

In this folder:

```sh
gcc -O2 -static -o tools/amirun/amirun.exe tools/amirun/amirun.c -lm
py tools/wolf/build.py
```

The first line is needed once: `amirun` runs DOOM-FX's original Amiga tools directly on Windows, so no Amiga, Kickstart
or Workbench is needed. The second takes about two minutes and writes `build/WolfensteinFX.sfc`. If a step stops, the
reason is at the end of `build/doom2/build_e1.log`.

The title screen is the DOS game's own.

## Playing

| | |
|---|---|
| Controls | as in SNES Doom; L and R step sideways |
| **Sharp View** (main menu and pause menu) | twice the detail from left to right, at a lower frame rate. Made for a faster Super FX: in Mesen, set the Super FX clock to 200 % |
| Restart, music, sound, cheats | press Start during the game |

There are no saves: pause, then **Cheats** and **Choose Floor** to carry on where you left off.

## How it works

`tools/wolf/build.py` runs the steps in order, and each script starts with a description. `wolf_data.py` holds the
tables that say what every wall and object of the DOS maps becomes; `wolf_wad.py` turns the maps into levels. The
`doom2` and `heretic` folders are the converter library, shared with
[Doom II for the SNES](https://github.com/loveatfirsthike/doom2-snes-tools) and
[Heretic SNES](https://github.com/loveatfirsthike/heretic-snes). Both of those projects came first, so some of the
library's names still speak of Doom and Heretic.

## License

The tools are released under the [GNU GPL v3](LICENSE), the license of DOOM-FX. The data of Wolfenstein 3D, Doom II and
WolfenDoom is not covered and not included; it belongs to id Software and to Laz Rojas. This is an unofficial,
non-commercial fan project. **Please don't share the ROMs you build**: they contain other people's work.
