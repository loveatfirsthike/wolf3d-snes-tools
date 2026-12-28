# Improvements, changes and compromises

What is different from the DOS game of 1992, and from SNES Doom of 1995, and why. The goal was the DOS game's own floors
and feel on the engine of SNES Doom.

## Improvements

Better than, or not found in, the DOS game or SNES Doom.

| Improvement | What it does for the game |
|---|---|
| **All 30 floors of the three Original Missions on one cartridge**, secret floors included | The engine had room for 27; three more level slots were added |
| **Two pictures on one cartridge: normal and Sharp View** | Sharp View doubles the detail from left to right and can be switched at any time, even in mid-fight. It suits an overclocked Super FX |
| **Classic or Enhanced**: the DOS game's own textures, or the shaded walls and doors id Software made for Doom II's secret levels | The look you remember, or the same look with more depth. Enhanced needs a `DOOM2.WAD` |
| **Doors slide sideways and are set into the wall** | They move like the DOS game's; SNES Doom's only go up. Enemies open them too |
| **An automap in Wolfenstein's lettering** | The DOS game has none. It shows only what you have seen, and a secret wall looks like any other wall |
| **Enemies seen from the front, the side and the back** | SNES Doom's always face you. Here you can see where a guard is looking and sneak up on him |
| **Shaded distance** | Long halls fade into the dark, which they do not in the DOS game |
| **Light by the lamps**: rooms with many lamps are brightest, rooms without any a little darker, and rooms that open to the outside are in full daylight | In the DOS game every room is equally bright |
| **More objects per level than SNES Doom**: 372 fixed and 132 moving, up from 180 and 100 | Every treasure, lamp and guard of the DOS floors is there; nothing is thinned out |
| **Bosses who can neither be held in place nor fire without a break** (see below) | A fight, on every skill |

## Like the DOS game

SNES Doom's rules that were replaced by Wolfenstein's.

| What | How |
|---|---|
| **Floors** | Built tile by tile from the DOS maps and checked against them, with all secret walls, lifts, keys and patrol routes |
| **Colours** | Walls, grey floor and each floor's own ceiling colour as in the DOS game, as near as one SNES palette allows |
| **Skills** | *Can I play, Daddy?* to *I am Death incarnate!*, each with the DOS game's own set of enemies and boss health. Enemies hit half as hard on the easiest |
| **Enemies** | DOS health and running speeds. Guards notice BJ in front of them, very near, or when he fires; until then they take double damage. Patrols walk the arrows of the DOS maps and open doors on their way |
| **Score, lives and treasure** | DOS points, an extra life each 40,000 |
| **Status bar, face and guns** | Redrawn from the DOS game, 216 pixels wide instead of 320 |
| **Music and sounds** | The DOS game's songs, played with instruments sampled from a model of the AdLib chip, and its digital sounds; a music test in the sound menu |
| **Everything around the game** | Credits, title, menus, *Get Psyched!*, floor tally with par times and ratios, *Read This!* and the episode endings, laid out again for the SNES screen. The texts are read from your own copy |
| **Death cam and BJ's victory jump** | *Let's see that again!* for Dr. Schabbs and Hitler; BJ runs out and jumps at the end of episode 1 |

## Changed on purpose

| Change | Why |
|---|---|
| **Bosses flinch differently on each skill** | In DOS they never do, which on a D-pad feels unfair, while SNES Doom's rules let a gatling gun hold them in place for good. *Can I play, Daddy?*: they can be held. The two middle skills: one short flinch, then nothing stops them until they have fired back. *Death incarnate*: they never flinch, as in DOS |
| **Bosses now and then break away to one side** before they fire again | They no longer stand still in front of you |
| **Hans Grosse has twice his DOS health** | He is the finale of an episode |
| **Dr. Schabbs keeps his distance** and changes place after a throw | He throws syringes; up close he was an easy target |
| **Chandeliers, lamps and other hanging things never block the way** | They hang above your head |
| **E2M8's great maze is smaller** (the floor has 23 secret walls instead of 179), and SS men stand in for its two Hans Grosses. All extra lives are still there | At more than twice the level limit it cannot fit. The two of them have no place in episode 2 |
| **E3M7's secret maze is a hall with a second secret wall**, nine chests and the secret lift | The floor was a fifth over the limit |
| **Look-alike stones are one stone** (three greys, two blues, two mossy ones) | You could hardly tell them apart, and each change of stone splits a wall |
| **The "Call Apogee" sign is gone** | The contest it belonged to never took place |

## Compromises

| Compromise | Why |
|---|---|
| **About 9 to 12 pictures a second; 6 to 8 in Sharp View** | That is what the Super FX 2 manages here. With its clock doubled in an emulator: 15, the most the engine can show, and about 11 in Sharp View |
| **The view is 216 of the screen's 256 pixels wide** | As in SNES Doom: the Super FX's drawing memory ends there |
| **At most 28 objects in view** | The engine draws the 28 nearest |
| **Enemies seen from four sides**, not eight as in DOS; shooting, being hit and falling only from the front, as in DOS | The cartridge has room for 256 pictures, and 245 are in use |
| **Patrols rest while you are far away** (16 tiles) | The engine keeps only so many enemies moving at once |
| **No saves** | As in SNES Doom. The pause menu's cheats let you choose a floor |
| **No Nocturnal Missions** (episodes 4 to 6) **and no Spear of Destiny** | They would need cartridges of their own |
| **No high score table** | Scores could not be kept without saves |

## How far it has been tested

A script checks every tile of the converted floors against the DOS maps. Another one plays all 30 floors in both pictures
on the hardest skill, jumping from room to room and pressing buttons at random, to find freezes. The game was also
played by hand in Mesen. **It has not been tried on real hardware.** Reports are welcome.
