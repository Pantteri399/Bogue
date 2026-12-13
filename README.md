# Bogue

![Bogue in the Old Quarry](quarry.png)

The Old Quarry generates a new 21 × 15 maze each round. Each corner has two clear routes with room to turn. Break timber crates to open paths between the stone walls.

On Windows install Python 3.12 or 3.13 and double-click Play.bat. First launch needs internet to install pygame-ce locally in .venv. For manual setup run `python -m pip install -r requirements.txt` and `python bogue.py`. The previous browser version remains available in index.html.

Choose Classic or Rogue. Press A / Cross or Space to join. For the arrow-key player hold Right Shift and press Space. Repeat to leave. Up to four people can share one PC. Only Classic fills unclaimed seats with bots. After at least one player joins, press Enter or controller Start to begin. Escape or B returns to the main menu.

| Input | Move | Drop |
| --- | --- | --- |
| Keyboard 1 | WASD | Space |
| Keyboard 2 | Arrow keys | Right Shift |
| Standard gamepad | Left stick or D-pad | A / Cross |

Press M to toggle audio. Connect SDL-compatible controllers via USB or Bluetooth and press a button with the game focused. Enter or Start begins, pauses, resumes or replays. Escape also pauses and resumes. F2 or controller Back returns to the main menu and clears scores and players.

Classic rules apply in the quarry. Dodge blasts, including your own. Crates can reveal extra capacity (+), longer range (R) or speed (>>). The last survivor wins. When all human players are out, the round ends immediately. Multiple surviving bots share the victory without individual points. No survivors or a timeout with multiple survivors including a human means a draw.

Use Up and Down or the controller stick or D-pad to highlight a menu option. Press Enter or A to select it. You can also click each option. Robots blink, walk and celebrate victories.

During battle press Start or Escape to pause. Choose Resume or Main Menu with the stick, D-pad or arrow keys and press A / Cross or Enter. Start, B or Escape resumes directly. Main Menu ends the battle and resets scores.

## Movement, bots and audio

Move freely with WASD, arrows, D-pad or the analog stick. Diagonals have the same maximum speed as straight movement. Bombs land at the nearest arena square.

In the lobby press Left or Right on the keyboard, D-pad or stick to change all bots. Easy bots react slowly and sometimes wander. Normal is the default. All bots move at the same base speed as human players and receive identical speed boosts. Hard bots check for an escape route before dropping a bomb.

G toggles the music. Classic uses the acoustic Drift loop and Rogue uses the heavier Iron loop. M mutes or restores all audio. Keep the audio folder alongside bogue.py.

Bogue starts fullscreen with a 16:9 layout. Press F11 to toggle windowed mode. Other screen shapes use black bars to keep the picture proportional. In Classic, crates fill 75% of available floor outside protected start areas.

## Rogue — Ascent

![Choose a locked wing in Rogue](doors.png)

Every party starts unbound. Classes unlock at the first workshop. Left and Right set difficulty. Bring one to four local players. There are no bot teammates.

Rounds contain one to four rooms and span 37 to 76 rows. Blast through barricades and defeat the enemy marked with a gold key in each room. Walk over the key and approach a door to unlock it automatically. Closed rooms stay dark until opened. Keys are shared.

Some four-room layouts let you pick either wing first. Use its key at the connecting side door, or return to the fork. Both wings must be opened before you can enter the last room. Gather all survivors at the final door with the last key to proceed directly to the next round. Every fifth exit takes you to the Forge first.

Walk onto a chest to receive four coins and one random bonus of blood, a bone or an upgrade point. Each round has a 40% chance of no chests, a 50% chance of one and a 10% chance of two.

![One wing opened while the second stays dark](branch.png)

 The camera follows the group vertically. Stay within eight rows of one another. Each new round restores one HP to survivors and returns fallen teammates with three HP. Losing the whole party ends the run and resets progress on retry.

Enemies cross planted bombs freely. Demons bite, skeletons throw bones that crack a crate on the first hit and break it on the second, and only slimes hop square by square. Every fifth round, defeat the Big Demon before leaving. Dodge its marked axe swing, step sideways out of the long quake lane and watch for reinforcements when the camera shakes.

| Enemy | Shared XP | Loot |
| --- | ---: | --- |
| Slime | 6 | Artifact chance of 1% / 3% / 5% on Easy / Normal / Hard |
| Demon | 10 | Blood |
| Skeleton | 16 | Bone |
| Big Demon | 45 | Blood |

XP is credited on defeat. Each level gives one point. The first level costs 20 XP and each subsequent level costs five more. Walk over drops to collect them before leaving. Crates drop coins. Artifacts grant five coins and one bonus point.

## Workshop

![Rogue workshop](shop.png)

After each fifth round, the Forge shows two offers. First choose a free team class, then pick one of its two paths. Both choices last for the run. Use Y on a controller or R on the keyboard to see the other pair of classes before committing. Both paths are always shown together.

| Class | First path | Second path |
| --- | --- | --- |
| Miner | Driller extends blasts through one crate | Blaster doubles bomb damage against enemies |
| Alchemist | Pyromancer adds four diagonal blast arms | Apothecary restores an extra HP each round |
| Melee | Knight swings a wide sword for two damage | Assassin lunges and strikes rapidly |
| Engineer | Gunner builds an automatic turret | Sapper sets up to three proximity mines |

Hold **Xbox X** (left face button), **E** (WASD) or **Right Ctrl** (arrows) to use Melee or Engineer skills. Melee auto-aims at nearby enemies. Engineers take 0.65 seconds to build. Each player can maintain one turret or three mines. New builds replace the oldest at the limit. Devices expire when the round ends.

After choosing a path, buy upgrades with points or collected loot. Only the purchased offer changes. R or Y refreshes both for free. Up and Down select, Enter or A confirms, and Start goes straight to the next round. Mouse clicks work too. The pool shrinks when upgrades reach their caps.

- Blast size adds 25% of base reach per rank up to three squares. Capacity tops out at five bombs, speed at +50%. Blast guard costs three points.
- Heart iron, Second wind, Bone ward, Grace, Siphon and Rations improve survival.
- Frostbite slows enemies, Shatter destroys incoming bones, Quick fuse shortens the timer and Afterglow extends blast duration.
- Lodestone increases pickup distance, Scholar boosts XP and Scavenger doubles coin pickups.
- Class-specific upgrades include Excavator for extra coins, Transmute for blood each round, Tempered edge for melee damage and Clockwork for faster builds.

Resources, upgrades and class choices are shared by all players in the run. Returning to the main menu or restarting after defeat resets them.
