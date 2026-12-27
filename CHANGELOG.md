# Changelog

## 0.2.2 (2026-12-27)

Needs AltUI 3.5.0 or newer.

- **Drawing a weapon while carrying the board**: the weapon wheel, X, Q and Use in the inventory now draw her weapon; the board is
  put away first (it vanishes, as with holding J). Riding, the weapon stays holstered as before.
- **Followers put their boards away with Jodi**: when she puts her board away, a follower carrying one puts it away too.

## 0.2.1 (2026-12-24)

Needs AltUI 3.5.0 or newer (for the deck previews and for 100 decks).

- **Up to 100 own deck pictures** (`Deck_1` ... `Deck_100`, was 30).
- **A replaced deck picture shows at once**: choosing a picture reads its file anew, so a picture replaced under the same name
  appears on the board without restarting the map (also by right-clicking its chip in AltUI).
- The deck chips in AltUI show each picture in the deck's long shape instead of a square.

## 0.2.0 (2026-12-19)

Needs AltUI 3.4.0 or newer.

- **Christ Air**: hold Q in the air; she takes the board in her front hand, stretches both arms out to the sides, legs hanging
  down. Release Q before the landing to put the board back under her feet; landing with the board still in her hand is a fall.
  Spins and air control keep working during it. Not for followers.
- **Every key can be changed** on the AltUI page (tab Settings, section Keys): call, push, brake, carve left and right, ollie,
  flip trick / grab, grind / manual, air control and Christ Air. Mouse buttons work too (the left and right button are the
  defaults for trick and grind); Esc cancels the wait for a key. Older settings keep the old keys.
- **Top speed (m/s)** (6-25, default 18): how fast pushing with W gets her, for smaller maps. Followers on their boards take the same top speed.
- **Turning (%)** (50-300, default 100): how tightly the board carves. Followers on their boards take it when it is above 100 %, so they keep up on her tight circles.
- **Camera**: the mouse wheel moves the camera closer or farther while riding (as AltUI does on foot; kept for the next ride), and
  **Camera follows the board** (on by default) can be switched off so the camera no longer turns back behind the board by itself.
- **Hide the crosshair while riding** (on by default): the game's centre dot is hidden while Jodi rides and comes back when she gets off.
- **Can fall** (on by default): switched off, no wall or landing throws Jodi off; walls stop the board, bad landings straighten out.
- **Ragdoll on hard falls** (off by default): a hard fall becomes full ragdoll physics with the speed of the ride; she gets up with
  the game's own get-up. Stumbles stay an animation.
- **Falls hurt Jodi** (off by default): a stumble costs about 3 % of her health, a hard fall 8-25 % by the speed of the impact.
- **Damage tears clothes** (off by default, only with Falls hurt Jodi): the damage of a fall can tear her clothes, whatever the
  game's own option "Allow Scars" says.
- **Trick stamp**: a landed trick (flips, shove-it, grab, Christ Air, spins from 180, grinds and manuals held at least 1 s) shows its
  name as a zine-style stamp at the top of the screen, several tricks of one jump side by side ("KICKFLIP + 360", "KICKFLIP + 50-50").
  Settings: Trick stamp on/off, Stamp colour, Stamp size (%), Stamp height (%). Jodi only.
- **Frontflip / Backflip** stamp: pitch rider and board a full turn with air control (Shift + W forward, Shift + S backward; from
  300 degrees, one word also for several turns) and land cleanly. Order: flip trick / Christ Air, then the flip, then the spin;
  three trick words at most (the spin goes first). Also before a grind ("BACKFLIP + 50-50").
- **Boards in maps** (racks and lying boards of a map such as Dead Ollie) show the player's own deck pictures when the map names
  none or names one the player does not have, each board the next picture; the built-in deck only when the folder holds none.
- Fix: the carried board's top end lies under her right forearm instead of hiding it.
- Fix: after a hard fall on a slope Jodi lies on the slope instead of half inside it (she and the ramp flickered and the camera
  looked through it); thrown off against a wall she is set down clear of it.
- Fix: a follower knocked down or ragdolled while riding lets go of her board (she lay on her back and was dragged along).
- Followers: no Christ Air, no falls, no stamp, as before. Fix: in a halfpipe a follower now keeps pushing until she rides as high as
  Jodi and airs out of it too (she used to match only Jodi's level speed, which is small on the walls, and stopped pushing).

## 0.1.0 (2026-12-17)

First version. Needs AltUI 3.3.0 or newer.

- Board for Jodi, called with J, with its own movement on traces: push, carve, brake, ramps, banks, halfpipes and the full pipe,
  falls with stumble or hard fall. Pushing takes it to 10 m/s in 2 s and on to 18 m/s within about 7.5 s: fast enough for big
  ramps and vert air out of a 5 m halfpipe.
- Ollie (charged), kickflip, heelflip, shove-it, grab, spins in the air, landings with alignment; air control with Shift (pitch
  and roll the board to match the landing slope).
- Grinds (50-50, boardslide) on rails and ledges, manual and nose manual, balance bar.
- Pick up, carry on her back, drop and jump on; get on a lying board with E; boards placeable in maps (`BP_DS_BoardSpot`) and the
  button "Put a board down".
- AltUI page with two tabs: **Settings** (call key, sound volume, deck picture from a folder with a built-in deck, grip colour per figure)
  and **Controls** (every key and how to do each trick).
- Followers ride along on their own boards (AltUI's vehicle for followers), jump low obstacles, sometimes trick or grind, use air
  control to land on their wheels, never fall.
- When zombies come near, a follower gets off (or puts down the board she carries) and fights; afterwards she gets back on or picks
  it up again. Knocked down, she lets go of the board and gets up first.
- Synthesised sounds: rolling, push, pop, landings, flip whoosh, three grind loops (rail, ledge, boardslide), clack, crash.
- A board nobody rides keeps to physics: it falls off steep walls and round corners, tips over onto its wheels or lies upside down;
  getting on stands it upright. Grinds go round the corners of polygonal edges (an octagonal fountain rim).
- While she rides or carries the board her weapon stays holstered (Jodi and followers); while she carries it the left click and the
  other keys that draw it do nothing, walking, jumping, climbing and E work as usual.
- All animations, the model, textures and sounds generated by script.
- Boards in maps without a dependency: a map places engine Target Points tagged `VehicleSpot.DeadSk8` (options `Pose=Ground|Rack`,
  `Color=#RRGGBB` for the grip, `Deck=<n or file>`); DeadSk8 lays a board down or hangs it in a rack there at level start. E or
  holding J takes a board from a rack; it keeps the map's look and is back after reloading.
- Vert air in round bowls follows the curving wall: an air that does not go straight up the wall comes back down into the bowl
  instead of flying out over the coping.
- J and E do nothing for the board while she is not free (on another vehicle, climbing, swimming, knocked down).
