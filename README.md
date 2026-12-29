# Wolfenstein FX: A better Wolfenstein 3D for the SNES, and it's build tools

Tools that turn **your own copies of Wolfenstein 3D and Spear of Destiny** into three Super Nintendo cartridges for the
Super FX 2 chip, with all 81 floors, secret floors included:

| | |
|---|---|
| **The Original Missions** | Episodes 1 to 3, 30 floors |
| **The Nocturnal Missions** | Episodes 4 to 6, 30 floors |
| **Spear of Destiny** | All 21 floors |

It runs on Randy Linden's *Reality Engine* from [DOOM-FX](https://github.com/RandalLinden/DOOM-FX), the engine behind
SNES Doom (1995). Maps are ported directly from the PC original, tile by tile; walls, enemies and scenery are id
Software's artwork, if you like with the shaded walls and doors of Doom II's secret levels; the status bar, guns, menus, music and
sounds ported from the PC original.

> **No game is included, and none will be.** There is no ROM, WAD, map, picture, sound or story text in this
> repository, and please don't ask for them in the issues. You need your own legally obtained files.

- [CHANGES.md](CHANGES.md): improvements, changes and compromises, and why
- [CREDITS.md](CREDITS.md): the people this stands on

## Two versions of each

| | |
|---|---|
| **Classic** | The textures you remember from the DOS original |
| **Enhanced** | Uses enhanced textures from Doom II. A `DOOM2.WAD` file is required for this one |

Everything else is the same in both.

## The easy way: the Wolfenstein FX Builder

A program for Windows 10 and 11 (64-bit), on the [Releases](https://github.com/loveatfirsthike/wolf3d-snes-tools/releases)
page. Nothing to install:

1. Unpack the zip into a folder of its own and start **Wolfenstein FX Builder**.
2. Drop your game folders on the window (one of the games is enough), and press **Download** for the DOOM-FX engine. For Enhanced, drop
   `DOOM2.WAD` too.
3. Tick what you want and press **Build**. Each ROM takes a few minutes.

## Your files

You need Wolfenstein 3D for its two cartridges and Spear of Destiny for the third; either is enough to start.

| What | |
|---|---|
| **Wolfenstein 3D**, the full DOS game with all six episodes, version 1.4 | The eight files `AUDIOHED`, `AUDIOT`, `GAMEMAPS`, `MAPHEAD`, `VGADICT`, `VGAGRAPH`, `VGAHEAD` and `VSWAP`, all ending in `.WL6`. The shareware version (`.WL1`) is not enough |
| **The game's program file**, `WOLF3D.EXE` | For its 256 colours, ceiling colours and par times. Tested with an unpacked `WOLF3D.EXE` and with `NewWolf.exe` from the *NewWolf* source port. If yours is still packed, the tools unpack it: that works with Spear of Destiny's own packed program, but nobody has tried it with a packed `WOLF3D.EXE` yet. Reports are welcome |
| **Spear of Destiny**, the full DOS game | The same eight files, ending in `.SOD`, and `SPEAR.EXE`. The Steam version works: its files are in the folder `base`, where the maps of the original game end in `.SD1`. The Builder picks the right ones by itself. The demo (`.SDM`) and the two add-on missions do not work |
| **Doom II**, only for Enhanced | The original PC `DOOM2.WAD`, version 1.9 |

The tools were made with these (MD5). An older Apogee release (`VGAGRAPH.WL6` with 276,096 bytes) was built and played
too: the Builder warns about it, but it works, apart from one slightly garbled row on the credits screen. Others are
untested:

| File | MD5 |
|---|---|
| `GAMEMAPS.WL6` | `a4e73706e100dc0cadfb02d23de46481` |
| `VSWAP.WL6` | `b8ff4997461bafa5ef2a94c11f9de001` |
| `VGAGRAPH.WL6` | `8b40b5b785f898e229bf1c2f2e3ee003` |
| `AUDIOT.WL6` | `2385b488b18f8721633e5b2bdf054853` |
| `GAMEMAPS.SOD` (`.SD1`) | `04f16534235b4b57fc379d5709f88f4a` |
| `MAPHEAD.SOD` (`.SD1`) | `276c79a4a6419db6b23e7699e41cb9fa` |
| `VSWAP.SOD` (`.SD1`) | `b1dac0a8786c7cdbb09331a4eba00652` |
| `VGAGRAPH.SOD` | `3b85f170098fb48d91d8bedd0cac4e0d` |
| `AUDIOT.SOD` | `10020fce0f04d21bd07b1b5b951c360a` |
| `DOOM2.WAD` | `30e3c2d0350b67bfbf47271970b74b2f` |

## Building from the source

For those who want to change something. You need about 1 GB of free disk space, **Python 3.11 or newer** with
`py -m pip install numpy scipy pillow`, a C compiler once ([MSYS2](https://www.msys2.org/) MinGW-w64), and these in this
folder:

| What | Where it goes |
|---|---|
| The `.WL6` files and the program | `WOLFENSTEIN/DOS/Wolfenstein 3D/` |
| The `.SOD` files and the program (rename `.SD1` to `.SOD`) | `WOLFENSTEIN/DOS/Spear of Destiny/` |
| `DOOM2.WAD`, for Enhanced | `Doom II/` |
| [SunlitSpace542's DOOM-FX fork](https://github.com/Sunlitspace542/DOOM-FX), commit `bc5ff3e` ([zip](https://github.com/Sunlitspace542/DOOM-FX/archive/bc5ff3e33838e7c39fb16ca82fdac4c8a8620f58.zip)) | `DOOM-FX-master/DOOM-FX-master_community_fork/` (so that `HD/`, `HD2/`, `HD3/` and `ACCESS/` are directly inside) |

```sh
gcc -O2 -static -o tools/amirun/amirun.exe tools/amirun/amirun.c -lm
py tools/wolf/build.py --fresh --classic
py tools/wolf/build.py --fresh
py tools/wolf/build.py --fresh --classic --game nocturnal
py tools/wolf/build.py --fresh --game nocturnal
py tools/wolf/build.py --fresh --classic --game spear
py tools/wolf/build.py --fresh --game spear
```

The first line is needed once: `amirun` runs DOOM-FX's original Amiga tools directly on Windows, so no Amiga, Kickstart
or Workbench is needed. The second builds Classic, the third Enhanced (or Classic too, if there is no `DOOM2.WAD`), and
the others do the same for the Nocturnal Missions and Spear of Destiny. Each takes about three minutes and goes to
`build/WolfensteinFX.sfc`, so rename or move one before you build the next (or name it with `-o`). If a step stops, the reason is at the end of
`build/doom2/build_e1.log`.

`py tools/builder/package.py` puts the Builder's zip together.

The title screen is the DOS game's own picture, read from your files, with the letters "FX" drawn for this project.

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

The tools are released under the [GNU GPL v3](LICENSE), the license of DOOM-FX. The data of Wolfenstein 3D, Spear of Destiny and Doom II
is not covered and not included; it belongs to its owners. This is an unofficial,
non-commercial fan project. **Please don't share the ROMs you build**: they contain other people's work.
