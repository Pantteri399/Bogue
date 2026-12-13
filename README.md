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

Open **Upgrades** in the main menu to browse effects, rank limits, costs, class paths, Classic pickups and the Rogue Bestiary. Switch tabs with Left or Right, the stick, D-pad, shoulder buttons or mouse. Press Escape or B to go back.

## Movement, bots and audio

Move freely with WASD, arrows, D-pad or the analog stick. Diagonals have the same maximum speed as straight movement. Bombs land at the nearest arena square.

In the lobby press Left or Right on the keyboard, D-pad or stick to change all bots. Easy bots react slowly and sometimes wander. Normal is the default. All bots move at the same base speed as human players and receive identical speed boosts. Hard bots check for an escape route before dropping a bomb.

G toggles the music. Classic uses the acoustic Drift loop and Rogue uses the heavier Iron loop. M mutes or restores all audio. Keep the audio folder alongside bogue.py.

Bogue starts fullscreen with a 16:9 layout. Press F11 to toggle windowed mode. Other screen shapes use black bars to keep the picture proportional. In Classic, crates fill 75% of available floor outside protected start areas.

## Rogue — Ascent

![Choose a locked wing in Rogue](doors.png)

Every party starts unbound. Choose a class after round 2 and a specialization after round 5. Left and Right set difficulty. Bring one to four local players. There are no bot teammates.

Rounds contain one to four rooms and span 37 to 76 rows. Blast through barricades and defeat the enemy marked with a gold key in each guarded room. Narrow halls are three to five tiles wide and automatically open a connected room. At a hallway fork, one wing opens at random. Walk over the key and approach a door to unlock it automatically. Closed rooms stay dark until opened. Keys are shared.

Some four-room layouts let you pick either wing first. Use its key at the connecting side door, or return to the fork. Both wings must be opened before you can enter the last room. Gather all survivors at the final door with the last key to finish the round. The first four exits grant blessings. Every fifth exit opens the Forge.

Walk onto a chest to launch an upgrade up to two tiles away. The player who picks it up keeps it. Each round has a 40% chance of no chests, a 50% chance of one and a 10% chance of two.

![One wing opened while the second stays dark](branch.png)

The camera follows the group vertically. Stay within eight rows of one another. Each new round restores one HP to survivors and returns fallen teammates with three HP. Losing the whole party ends the run and resets progress on retry.

Enemies cross planted bombs freely. Demons bite, skeletons throw bones that crack a crate on the first hit and break it on the second, and slimes hop freely in any direction. Every fifth round, defeat the Big Demon before leaving. Dodge its marked axe swing, step sideways out of the long quake lane and watch for reinforcements when the camera shakes.

| Enemy | Shared XP | Loot |
| --- | ---: | --- |
| Slime | 6 | Artifact chance of 1% / 3% / 5% on Easy / Normal / Hard |
| Demon | 10 | Blood |
| Skeleton | 16 | Bone |
| Big Demon | 45 | Blood |

XP is credited on defeat. Each level gives one point. The first level costs 20 XP and each subsequent level costs five more. Walk over drops to collect them before leaving. Crates drop coins. Artifacts grant five coins and one bonus point.

## Rogue threat and reinforcements

The HUD shows the full threat budget for each combat room in the round. Hallways and secret vaults have separate rules. Each room buys its own group. A 5-threat room might buy one gray Skeleton, one red Demon or five gray Slimes.

Each early round multiplies the previous rounded budget by 1.25 and rounds up. After round 5, growth starts gently and accelerates toward 150,000. For `x = round - 5`, the budget through round 30 is `ceil(5 × exp(0.24x + kx²))`, where `k = (ln(30000) - 6) / 625`. Beyond 30 the logarithmic growth rate stays at its round 30 value.

| Round | Threat | Round | Threat | Round | Threat |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1 | 11 | 28 | 21 | 1,359 |
| 2 | 2 | 12 | 38 | 22 | 2,169 |
| 3 | 3 | 13 | 54 | 23 | 3,510 |
| 4 | 4 | 14 | 76 | 24 | 5,758 |
| 5 | 5 | 15 | 110 | 25 | 9,578 |
| 6 | 7 | 16 | 162 | 26 | 16,153 |
| 7 | 9 | 17 | 241 | 27 | 27,620 |
| 8 | 11 | 18 | 364 | 28 | 47,884 |
| 9 | 15 | 19 | 556 | 29 | 84,168 |
| 10 | 20 | 20 | 864 | 30 | 150,000 |

Balanced groups mix types, swarms favor smaller enemies, elites spend heavily on individual enemies, ambushes favor the flanks and sieges prioritize Skeletons. Wave rooms deploy up to three at a time. Champion rooms prioritize a modified enemy when affordable. Each combat room supports one active guard per 40 tiles of room area, rounded down and limited to 5–12. When space opens, queued guards arrive after three seconds. If the key carrier falls with guards still queued, the next wave takes the key.

Every fifth round ends with a scripted Big Demon in addition to the room budget. The boss counts toward the active limit. Two threat are reserved for its roar. If it falls before summoning both Demons, the remainder joins the queue. Round 5 keeps the original gray boss with 5 HP and only three threat for other guards. Bosses turn red at 10, orange at 15, yellow at 20 and blue from 25 onward. Ordinary Big Demons unlock in round 6 and cannot summon.

### Bestiary

Open **Upgrades → Bestiary** for the multipliers. Gray Slimes and Demons cost 1, Skeletons cost 5 and Big Demons cost 20. Multiply the base cost by rarity and then by any modifier. Health bars show remaining HP rounded up. Combat preserves fractional HP. Loot multiplies the quantity of a successful drop, including a Slime’s artifact drop. Drop chances, shared XP and keys stay unchanged.

| Rarity | Threat | Speed | HP | Damage | Loot |
| --- | ---: | ---: | ---: | ---: | ---: |
| Gray | 1× | 1× | 1× | 1× | 1× |
| Red | 5× | 1.25× | 1.5× | 1× | 2× |
| Orange | 25× | 1.3× | 2.25× | 1× | 4× |
| Yellow | 125× | 1.4× | 5× | 2.5× | 8× |
| Blue | 1,000× | 1.5× | 16× | 5× | 16× |

A **Champion** has a + beside its HP. Its 5× cost buys a tougher target with an explicit 2× HP bonus. Speed, damage and loot stay at their rarity values. For example, a red Champion Demon costs 25 threat, has 3 HP and drops two Blood. Add entries to `MODIFIERS` in `encounters.py` to configure cost, health and loot independently. Each defaults to 1×.

Run `python -m unittest` from the repository root after installing the requirements.

## Secret vaults

Each round has a 15% chance of hiding a vault. Look for a cracked brick and blast it open. A safe chest gives ten coins and an upgrade. The chance of a Mimic is 20% on Easy, 35% on Normal and 50% on Hard.

The Mimic pulls all surviving players into the vault and seals the entrance. Dodge the fan of damaging silver coins. Defeating it reopens the vault and awards 40 XP. Open the ruby chest for 20 coins and a premium upgrade.

![Mimic firing a silver volley](mimic.png)

## Early blessings and classes

After each of rounds 1–4, every player picks one of three different blessings. These free choices last until the run ends. You cannot reroll blessings or get the same one twice. After round 2, pick your class immediately after your blessing. Reroll the class pair for free to see the other two. After round 5, choose one of your class’s two specializations, then shop before starting round 6.

| Blessing | Personal effect |
| --- | --- |
| Fleet | Move 5% faster |
| Spark | Add 12.5% of base blast reach |
| Vigor | Add half a heart to maximum HP |
| Haste | Recover skill cooldowns 10% faster and shorten bomb fuses by 0.1 seconds |
| Fortune | Each coin, blood or bone pickup has a 10% chance to give an extra unit |
| Insight | Gain 10% more XP, rounded to the nearest whole XP per enemy |
| Renewal | Heal an extra 0.5 HP between rounds when alive |
| Prosperity | Earn 1.25× coins from pickups, artifacts and vaults, including Scavenger bonuses. Quarter-coins accumulate in your own bag |
| Reserve | Exceed your bomb capacity by one once per round |
| Resolve | Take 5% less damage |
| Reach | Collect dropped loot from half a tile farther away |

| Class | First path | Second path |
| --- | --- | --- |
| Miner | Driller extends blasts through one crate | Blaster doubles bomb damage against enemies |
| Alchemist | Pyromancer adds four diagonal blast arms | Apothecary restores an extra HP each round |
| Melee | Knight swings a wide sword for two damage | Assassin lunges and strikes rapidly |
| Engineer | Gunner builds an automatic turret | Sapper sets up to three proximity mines |

Hold **Xbox X** (left face button), **E** (WASD) or **Right Ctrl** (arrows) to use Melee or Engineer skills. Melee auto-aims at nearby enemies. Engineers take 0.65 seconds to build. Each player can maintain one turret or three mines. New builds replace the oldest at the limit. Devices expire when the round ends.

## Workshop

The Forge opens after rounds 5, 10, 15 and every fifth round thereafter. Each player has a separate panel showing their own inventory, prices and effects. Select a row and confirm, or click it. Everyone must finish their choices and select **Ready** to continue. Confirm again to unready while waiting.

![Personal Rogue shops](shop.png)

### Core shop

Spend one upgrade point per choice. Blast size adds 25% of base reach, Capacity adds one active bomb and Speed adds 10% movement speed. Each purchase removes that row for the rest of your run. Nothing replaces it. You can buy all three in one visit. Only these upgrades cost points, and chests draw from the loot upgrades.

### Loot shop

Each player sees three rotating offers drawn from general upgrades and their class upgrade. Each row lists the items you must pay. For example, Scavenger costs one bone **and** three coins. Buying deducts those items from your own bag and refreshes just that slot. If you cannot afford an offer, you keep your items and the offer stays.

Use the reroll control below or click the controls at the bottom of your panel to refresh your loot offers for free. Rerolling leaves your core choices and other players’ shops untouched. The shop favors new offers, excludes maxed upgrades and shows fewer rows if fewer than three remain. See **Upgrades** in the main menu for prices and rank limits.

- Blast guard costs eight coins and two bones and blocks bomb damage.
- Heart iron, Second wind, Bone ward, Grace, Siphon and Rations improve survival.
- Frostbite slows enemies, Shatter destroys incoming bones, Quick fuse shortens the timer and Afterglow extends blast duration.
- Lodestone increases pickup distance, Scholar boosts XP and Scavenger doubles coin pickups.
- Class-specific upgrades include Excavator for extra coins, Transmute for blood each round, Tempered edge for melee damage and Clockwork for faster builds.

| Player | Select | Buy | Reroll | Ready |
| --- | --- | --- | --- | --- |
| WASD | W / S | Space | R | Enter in co-op |
| Arrows | Up / Down | Right Shift | Slash | Right Ctrl |
| Controller | Stick or D-pad | A | Y | Start |

In solo play Enter confirms the selected option. Each player has their own loot, points, upgrades, class and specialization. Everyone earns XP from defeated enemies. Returning to the main menu or restarting after defeat resets them.
