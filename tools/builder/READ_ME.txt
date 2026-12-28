WOLFENSTEIN FX BUILDER
======================

Makes a Super Nintendo ROM from your own copy of Wolfenstein 3D: the three Original Missions, all
30 floors, secret floors included. There are two versions, and you can build one or both:

  Classic Wolf 3D      The textures you remember from the DOS original.
  Enhanced Wolf 3D     Uses enhanced textures from Doom II. A Doom2.wad file is required for this one.

No game is included. You need Windows 10 or 11 (64-bit), and:

  1. Wolfenstein 3D, the full DOS game, version 1.4: the eight files ending in .WL6 and the game's
     program, WOLF3D.EXE. The shareware version (.WL1) is not enough.
  2. The DOOM-FX engine: press Download in the builder.
  3. Only for Enhanced Wolf 3D: DOOM2.WAD, version 1.9 (14,943,400 bytes), from the original PC
     game.


HOW TO USE IT
-------------

  1. Unpack the whole zip into a folder of its own, for example C:\WolfFX.
  2. Start "Wolfenstein FX Builder".
  3. Drop your Wolfenstein 3D folder on the window, and press Download. For Enhanced, drop
     DOOM2.WAD too.
     With "Choose files", pick any one of the .WL6 files: the builder finds the others next to it.
  4. Tick what you want and press Build. Each version takes a few minutes.

The ROMs appear in the ROMs folder. Play them in an accurate emulator such as Mesen. They need the
Super FX 2 chip; they have not been tested on real hardware.

Windows may warn that the program is from an unknown publisher: it isn't signed, because a
signature costs money. The source code of everything is in the "files" folder and on
https://github.com/loveatfirsthike/wolf3d-snes-tools


IF SOMETHING GOES WRONG
-----------------------

  - "Another release": your files differ from the ones the builder was made with. It may still
    work, but nobody has tried it.
  - "The program is missing": drop WOLF3D.EXE on the window as well.
  - A build stops: the message names the log file. Please add it to an issue on GitHub, but never
    add game files or a ROM.
  - To start over, delete the "WOLFENSTEIN", "Doom II", "build" and "DOOM-FX-master" folders in
    "files".


Please don't share the ROMs you build: they contain id Software's work.
Free, unofficial and not for sale. License: GNU GPL v3 (see the Licenses folder).
