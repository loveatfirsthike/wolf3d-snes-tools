WOLFENSTEIN FX BUILDER
======================

Makes Super Nintendo ROMs from your own copies of Wolfenstein 3D and Spear of Destiny. There are
three cartridges, with all their floors, secret ones included:

  The Original Missions      Wolfenstein 3D, episodes 1 to 3 (30 floors).
  The Nocturnal Missions     Wolfenstein 3D, episodes 4 to 6 (30 floors).
  Spear of Destiny           All 21 floors.

Each comes in two versions, and you can build any of them:

  Classic      The textures you remember from the DOS original.
  Enhanced     Uses enhanced textures from Doom II. A Doom2.wad file is required for this one.

No game is included. You need Windows 10 or 11 (64-bit), and:

  1. One of these games, or both. You only need the one you want to build.
     Wolfenstein 3D, the full DOS game, version 1.4: the eight files ending in .WL6 and the game's
     program, WOLF3D.EXE. The shareware version (.WL1) is not enough.
     Spear of Destiny, the full DOS game: the eight files ending in .SOD and the game's program,
     SPEAR.EXE. The Steam version works too: its files are in the folder "base". The demo (.SDM)
     is not enough, and the two add-on missions are not supported.
  2. The DOOM-FX engine: press Download in the builder.
  3. Only for Enhanced: DOOM2.WAD, version 1.9 (14,943,400 bytes), from the original PC
     game.


HOW TO USE IT
-------------

  1. Unpack the whole zip into a folder of its own, for example C:\WolfFX.
  2. Start "Wolfenstein FX Builder".
  3. Drop your game folders on the window, and press Download. For Enhanced, drop
     DOOM2.WAD too.
     With "Choose files", pick any one of a game's files: the builder finds the others next to it.
  4. Tick what you want and press Build. Each ROM takes about three minutes, all six
     about 20.

The ROMs appear in the ROMs folder. Play them in an accurate emulator such as Mesen. They need the
Super FX 2 chip; they have not been tested on real hardware.

Windows may warn that the program is from an unknown publisher: it isn't signed, because a
signature costs money. The source code of everything is in the "files" folder and on
https://github.com/loveatfirsthike/wolf3d-snes-tools


IF SOMETHING GOES WRONG
-----------------------

  - "Another release": your files differ from the ones the builder was made with. It may still
    work, but nobody has tried it.
  - "The program is missing": drop WOLF3D.EXE or SPEAR.EXE on the window as well.
  - A build stops: the message names the log file. Please add it to an issue on GitHub, but never
    add game files or a ROM.
  - To start over, delete the "WOLFENSTEIN", "Doom II", "build" and "DOOM-FX-master" folders in
    "files".


Please don't share the ROMs you build: they contain id Software's work.
Free, unofficial and not for sale. License: GNU GPL v3 (see the Licenses folder).
