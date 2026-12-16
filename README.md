# Bogue v0.5.3 • Ascent in the browser

Serve this branch as a static HTTPS site (for example GitHub Pages). For local testing, run `python -m http.server 8000` and open http://localhost:8000. Everyone needs the same build. The Windows launcher still opens the v0.4 desktop game.

1. Enter a name, choose **Classic** or **Rogue**, then **Make Room**. Tap the code to copy it.
2. Friends enter the six characters and tap **Join Room**. Use **Kick** beside a guest to remove them from the lobby. A kick does not ban a player from rejoining.
3. Everyone, including the host, taps **Ready**. Wait for Python and Pygame to load on each device (about 18 MB from jsDelivr on first use). The host can start with 2–10 players. Changing modes resets readiness.
4. Keep the host tab awake and visible. The host runs the game and can pause or return the party to the lobby. If a guest disconnects, the group returns to the lobby. Leaving as host ends the room. Mid-round joins and host migration are unsupported.

Use the left joystick and **Drop** together. In Rogue, tap **Dash** or hold the ability button. Use the on-screen class and shop choices. On keyboard use WASD or arrows, Space, Alt, E, Esc and M. **Fullscreen** depends on browser support. On iPhone, try Safari’s Add to Home Screen. Each online camera follows its player. The mobile layout works best in landscape.

### Graphics

**Settings → Graphics** switches between **Fast** (default, pixel scaling) and **Smooth** (filtered arena and lighting). Each device remembers its own preference. The simulation runs at 30 steps per second in both modes. The host stops sending game steps while everyone is browsing a shop and resumes when a player makes a choice.

### Player indicators

Enable the FPS counter in **Settings** on the main menu or pause screen. It measures rendered frames and starts off by default. In Rogue, the blue bar tracks skill recharge and the gold bar below it tracks the next dash charge. Each disappears when fully recharged. Online, a guest’s round trip to the host appears below their character in yellow at 101–199 ms and red at 200 ms or higher.

### Restored from v0.4

The browser loads the same Python modules as the Windows game through Pyodide 0.27.7 and pygame-ce 2.4.1. Classic uses Old Quarry and fills empty seats up to four with bots. **Local co-op** opens the earlier browser game.

In Rogue, blast the north gate, hunt key carriers and explore 12–20 rooms per round. Look for branching paths, vaults, the Merchant and optional fights. Gather at the exit. Choose blessings through round 10 and a class after round 2. Every fifth round has a sealed boss encounter and a workshop. Open **Pause → My character** for equipment and skill details.

**Save run** stores a checkpoint on the host device. Solo and online use separate browser storage slots. New rounds autosave. Choose Rogue and **Load saved run** to rebuild the saved round with the same progression. In online play, join in the original order and ready up before the host loads the run. Clearing site data removes these saves.

The host distributes the random seed and ordered inputs for fixed 30 Hz simulation steps. Each browser runs the original rules and draws its own view. A periodic check stops a diverging client. The touch menus, inventory, sound playback and camera framing use browser controls. Keep the tab active while playing.

Networking uses [PeerJS](https://peerjs.com/) 1.5.5 (bundled under the MIT license), PeerJS Cloud signaling and the library's default ICE servers. Share codes privately. Peers may see each other's network addresses. Connection success depends on network and relay availability. Ten seats can be demanding on a phone's upload and CPU.

### Browser checks

Install Python Playwright and Chromium. Run `python browser_smoke.py` from the repository root for a local signaling test with real WebRTC. On machines without WebRTC connectivity, `BOGUE_TEST_DOUBLE=1 python browser_smoke.py` substitutes a local message channel. The smoke test checks ten lobby seats, readiness and kicks, then plays Classic and Rogue on two clients. Run `python browser_engine_checks.py` with pygame-ce installed to check spawns, rewards, saved progression and milestone arenas. For an internet check, join from a second device on mobile data and verify both cameras, simultaneous movement and actions, and return to lobby.

## Bogue v0.4 • Desktop

![Bogue in the Old Quarry](quarry.png)

The Old Quarry generates a new 21 × 15 maze each round. Each corner has two clear routes with room to turn. Break timber crates to open paths between the stone walls.

On Windows install Python 3.12 or 3.13 and double-click Play.bat. First launch needs internet to install pygame-ce locally in .venv. For manual setup run `python -m pip install -r requirements.txt` and `python bogue.py`. The previous browser version remains available in legacy.html.

Choose Classic or Rogue. Press A / Cross or Space to join. For the arrow-key player hold Right Shift and press Space. Repeat to leave. Up to four people can share one PC. Only Classic fills unclaimed seats with bots. After at least one player joins, press Enter or controller Start to begin. Escape or B returns to the main menu.

**Saving a Rogue run** — Pause and choose **Save Game** below **My Character**. This replaces the single local save in `~/.bogue/rogue.json`. Choose **Rogue → Load Game** and join in the original order to reclaim saved characters. The saved round restarts on a fresh map with the saved difficulty and character progress. Only joined seats play. Saving again with a smaller party drops absent characters from the slot.

Extra players start at level 1 with no XP or equipment. They get one blessing per completed blessing round (up to 10). The first two are Mastery and the rest are random. From round 3 onward, anyone without a class chooses one before play resumes.

| Input | Move | Drop |
| --- | --- | --- |
| Keyboard 1 | WASD | Space |
| Keyboard 2 | Arrow keys | Right Shift |
| Standard gamepad | Left stick or D-pad | A / Cross |

In Rogue, press Left Alt (WASD), Right Alt (arrows) or B / Circle (controller) to dash two tiles in your movement direction or last facing direction. Each press spends one charge. Every Rogue player starts with one charge that refills in 3 seconds. Classic has no dash.

Only Scouts can buy dash upgrades in Rogue. The three movement upgrades start at 4 coins and 1 Bone. Dash cooldown reduces recharge to 2 then 1 second. Scouts start with three charges. Dash charge raises capacity to four then five. Charges refill one at a time and reset each round. Dash distance adds 25% then 40% over base distance. The Knight slash remains independent.

Press M to toggle audio. Connect SDL-compatible controllers via USB or Bluetooth and press a button with the game focused. Enter or Start begins, pauses, resumes or replays. Escape also pauses and resumes. F2 or controller Back returns to the main menu and clears scores and players.

Classic rules apply in the quarry. Dodge blasts, including your own. Crates can reveal extra capacity (+), longer range (R) or speed (>>). The last survivor wins. When all human players are out, the round ends immediately. Multiple surviving bots share the victory without individual points. No survivors or a timeout with multiple survivors including a human means a draw.

Use Up and Down or the controller stick or D-pad to highlight a menu option. Press Enter or A to select it. You can also click each option. Robots blink, walk and celebrate victories.

During battle press Start or Escape to pause. Choose Resume or Main Menu with the stick, D-pad or arrow keys and press A / Cross or Enter. Start, B or Escape resumes directly. Main Menu ends the battle and resets scores.

Open **Field Guide** from the main menu or while paused to browse effects, rank limits, costs, class skills, Classic pickups and the Rogue field guide. Switch tabs with Left or Right, the stick, D-pad, shoulder buttons or mouse. Up and Down switch tab rows. Foes 1 and 2 list the earliest possible room rolls for Easy, Medium and Hard. Press Escape or B to go back.

## Original Switch Joy-Cons on Windows

Connect the PS4 controller by USB or Bluetooth and pair each Joy-Con separately with Windows over Bluetooth. Open **Play.bat** as usual. Bogue treats each Joy-Con as a separate sideways controller by default. Hold each with SL and SR on top.

Choose Classic or Rogue. The lobby should show three controllers. Press Cross on the PS4 controller and the bottom face button on each sideways Joy-Con to join. Once three players have joined, press Options, Minus or Plus to start.

On a sideways Joy-Con, the bottom face button confirms and drops bombs. Right dashes or goes back. Hold left for your class skill. Top rerolls in the shop. Minus or Plus also pauses and finishes shopping.

If Windows exposes only one virtual controller for both halves, close the software combining them and restart Bogue. To deliberately use both halves as one controller, open **Play Paired Joy-Cons.bat** instead. These defaults apply to the Python game only.

## Movement, bots and audio

Move freely with WASD, arrows, D-pad or the analog stick. Diagonals have the same maximum speed as straight movement. Bombs land at the nearest arena square.

In the lobby press Left or Right on the keyboard, D-pad or stick to change all bots. Easy bots react slowly and sometimes wander. Medium is the default. All bots move at the same base speed as human players and receive identical speed boosts. Hard bots check for an escape route before dropping a bomb.

G toggles the music. Classic uses the acoustic Drift loop and Rogue uses the heavier Iron loop. M mutes or restores all audio. Keep the audio folder alongside bogue.py.

Bogue starts fullscreen with a 16:9 layout. Press F11 to toggle windowed mode. Other screen shapes use black bars to keep the picture proportional. In Classic, crates fill 75% of available floor outside protected start areas.

## Test Lab

Double-click **Test Lab.bat** on Windows or run `python simulator.py` with the game dependencies installed. Pick a round (1–30) and difficulty, then press **Generate map**. Click a room to inspect its enemies, damage, HP, modifiers, chest odds and estimated coins. **Simulate 1,000 maps** runs the generator at the selected round and difficulty. It reports room counts, route lengths, threat and estimated clear-chest coins assuming full clears. Stop early to see a partial sample. Lilac marks each secret and the legend lists its room number. The preview assumes previous milestone bosses were defeated.

Select **Shop & stats** to preview merchant stock at any round. Pick a class, level and ascension. Click upgrades to increase their ranks or right-click to decrease them. Switching class keeps shared upgrades. **Generate shop** rerolls stock without changing the build. The lab runs separately from your game.

In Rogue, open **My Character** from pause or the shop to check damage per hit before enemy defenses. Scout dash damage is per projectile.

## Rogue — Ascent

![Choose a locked wing in Rogue](doors.png)

Every party starts unbound. Press Ability to swing a stick every 3 seconds, dealing 1 damage to all visible enemies within 1 tile. Choose a class after round 2 and shop after round 5. Left and Right set difficulty. Bring one to four local players. There are no bot teammates.

Rounds contain 12 to 20 rooms. In round one, reaching a side branch’s dead end opens the Merchant there. Spokes and Orchard layouts add diagonal barricades and regularly spaced cover. Players cannot walk or dash through enemies. The route can go left, up or right. Blast through barricades and defeat the enemy marked with a gold key in each guarded room. Narrow halls are three tiles wide and automatically open a connected room. At a hallway fork, one wing opens at random. Walk over the key and approach a door to unlock it automatically. Closed rooms stay dark until opened. Keys are shared.

The shortest route visits 4–9 rooms before the final room, including the starting room. Side paths split off for 1–4 rooms and end without reconnecting. Backtrack through open doors to return. Oval, cross, diamond, hourglass and terraced rooms have passages carved from the doors to the center. Crown, Crossroads, Labyrinth and Sanctum add new cover patterns. Gather all survivors at the final door with the last key to finish the round. The first ten exits grant blessings. Every fifth exit opens the Forge.

### Chest rewards

Clear a combat room, including reinforcements, to light the central altar. After 1.5 seconds a chest appears. Chest quality increases with depth. A dead end uses the last row regardless of depth.

| Depth | Normal | Lapiz | Ruby |
| --- | --- | --- | --- |
| 1–2 | 95% | 5% | 0% |
| 3–4 | 85% | 14% | 1% |
| 5–6 | 75% | 22% | 3% |
| 7–8 | 65% | 30% | 5% |
| 9+ | 55% | 35% | 10% |
| Dead end | 35% | 45% | 20% |

Walk onto a chest to collect its contents. Each other player also gets 25% of the coins and materials, including fractional shares. Only the opener receives upgrades. Coins and materials gain +100% per complete pair of base threat digits (2× at 10, 3× at 1,000, 4× at 100,000). Every fifth round adds another +100%. Drop chances and free upgrade ranks stay the same. Bosses have a 25% chance to leave a normal chest.

| Chest | Coins | Budget | Artifact | Blood | Bone |
| --- | --- | --- | --- | --- | --- |
| Normal | 5–10 | 6 | 3% | 10% | 25% for one |
| Lapiz | 12–17 | 15 | 7% | 17% | 42% for one |
| Ruby | 20–25 | 24 | 12% | 25% | 60% for one or two |

Coins are guaranteed. Roll from left to right for affordable materials. Artifacts cost 6 budget, blood 4 and bones 3 each. Every remaining 6 buys one random rank of Blast size, Capacity or Speed below its cap. Each can drop once per chest and again in later chests. Only chests award artifacts.

![One wing opened while the second stays dark](branch.png)

The camera follows the midpoint of the living party at a fixed height of 15 rows. The screen edges block movement. Move together to scroll farther in either axis. Each new round restores one HP to survivors and returns fallen teammates with three HP. Losing the whole party ends the run and resets progress on retry.

Enemies cross planted bombs freely. Demons bite, skeletons throw bones that crack a crate on the first hit and break it on the second, and slimes hop freely in any direction. Every fifth round ends in a named boss fight. Watch for marked attack lanes and incoming waves.

| Enemy | Shared XP | Loot |
| --- | ---: | --- |
| Slime | 6 | None |
| Demon | 10 | Blood |
| Skeleton | 16 | Bone |
| Big Demon | 45 | Blood |

XP is credited on defeat. Each level gives one point. The first level costs 20 XP and each subsequent level costs five more. Walk over drops to collect them before leaving. Crates give no coins. Blood-bearing enemies roll a 10% drop chance.

## Rogue threat and reinforcements

The entrance is depth 1. Each door adds a level, including sideways movement. The HUD shows base threat and the current room’s adjusted budget. Boss stats follow their own curve.

| Depth | Threat | Regular HP | Regular damage |
| --- | --- | --- | --- |
| 1 | 100% | 100% | 100% |
| 2 | 115% | 105% | 100% |
| 3 | 130% | 110% | 105% |
| 4 | 150% | 115% | 110% |
| 5 | 175% | 120% | 115% |
| 6 | 200% | 125% | 120% |
| 7 | 230% | 130% | 125% |
| 8 | 260% | 135% | 130% |
| 9+ | 300% | 140% | 135% |

The first through fourth rooms off the main route multiply threat by 1.10, 1.25, 1.45 and 1.70. Their chest coins and materials increase by 15%, 35%, 60% and 100%. Upgrades stay personal.

Each combat room selects 1–3 enemy types. Scripted summons can add others. Doors show danger before entry. Eligible rooms after the entrance roll a 45% chance of a special type. Depths 3–4, 5–6, 7–8 and 9+ roll modifiers at 20%, 40%, 60% and 80% with caps of 1, 1, 2 and 3. See **Field Guide → Rooms** for effects and controls.

The threat table below shows base values. Hallways and secret vaults have separate rules. Each room buys its own group. A 5-threat room might buy one gray Skeleton, one red Demon or five gray Slimes.

Easy, Normal, Hard and Expert start at 1, 3, 5 and 10 threat. All four converge at 150 on round 5. From round 10 to round 30, threat grows exponentially from 1 000 to 6 666 666. After round 30 it increases by about 27.43% per round.

| Round | Threat | Round | Threat | Round | Threat |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1 | 11 | 1 553 | 21 | 126 809 |
| 2 | 26 | 12 | 2 412 | 22 | 196 945 |
| 3 | 61 | 13 | 3 746 | 23 | 305 873 |
| 4 | 101 | 14 | 5 818 | 24 | 475 046 |
| 5 | 150 | 15 | 9 036 | 25 | 737 788 |
| 6 | 225 | 16 | 14 034 | 26 | 1 145 848 |
| 7 | 340 | 17 | 21 796 | 27 | 1 779 600 |
| 8 | 500 | 18 | 33 850 | 28 | 2 763 871 |
| 9 | 750 | 19 | 52 573 | 29 | 4 292 529 |
| 10 | 1 000 | 20 | 81 650 | 30 | 6 666 666 |

Balanced groups mix types, swarms favor smaller enemies, elites spend heavily on individual enemies, ambushes favor the flanks and sieges prioritize Skeletons, Wisps and Bombardiers. Wave rooms deploy up to three at a time. Champion rooms prioritize a modified enemy when affordable. Each combat room supports one active guard per 40 tiles of room area, rounded down and limited to 5–12. When space opens, queued guards arrive after three seconds. If the key carrier falls with guards still queued, the next wave takes the key.

### Bestiary

Open **Field Guide** from the main menu or while paused. The Foes, Rarity, Auras and Bosses tabs explain attack cues and prices. Each health bar shows HP rounded up and, for rare foes, the loot multiplier. Combat keeps fractional HP. Loot multiplies the quantity of a successful drop, including Slime artifacts. The same rarity multiplier applies to shared XP before personal Scholar bonuses. Keys and drop chances stay unchanged.

| Enemy | Gray cost | Base HP | Behavior and counterplay |
| --- | ---: | ---: | --- |
| Slime | 1 | 1 | Dodge its hops |
| Demon | 1 | 1 | Stay beyond bite range |
| Skeleton | 5 | 2 | Use cover to stop bones |
| Big Demon | 20 | 5 | From round 6. Step across the marked axe lane. Ordinary giants cannot summon |
| Bat | 3 | 1 | Flies over crates. Step out of the dive line. |
| Spider | 4 | 2 | Leaves slowing webs. Cross after the threads fade. |
| Charger | 7 | 3 | Sidestep its rush. Wall impacts stun it. |
| Shield Skeleton | 8 | 3 | Blocks front hits. Flank it or bait a missed bash. |
| Necromancer | 12 | 4 | Interrupt its chant to prevent a skeleton revival. |
| Burrower | 6 | 2 | Watch the moving dirt. Leave the emergence ring. |
| Wisp | 6 | 2 | Floats over crates. Hit while charging a slow orb. |
| Bombardier | 9 | 3 | Lure foes into its delayed blast and leave the ring. |
| Mimicling | 3 | 2 | False coin. Back away when its teeth appear. |
| Pack Howler | 8 | 3 | Hit during the howl before nearby foes rally. |
| Caterpillar | 3 | 4 | Blocks your path. Keep a lane open. |

The eleven new species give 6 XP plus twice their base cost. Shield Skeletons and Necromancers drop bone, the others drop blood. A raised skeleton cannot drop another key, reward or corpse. A Mimicling disguises itself only as a coin. Its disguise and the sealed vault Mimic are separate encounters.

| Rarity | Threat | Speed | HP | Damage | Attack rate | Loot |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Gray | 1× | 1× | 1× | 1× | 1× | 1× |
| Red | 5× | 1.25× | 3× | 1.5× | 1.1× | 2× |
| Orange | 25× | 1.35× | 10× | 2× | 1.2× | 4× |
| Yellow | 125× | 1.4× | 30× | 2.25× | 1.3× | 8× |
| Blue | 1,000× | 1.5× | 100× | 2.5× | 1.4× | 16× |
| Purple | 5,000× | 1.7× | 500× | 3.5× | 1.5× | 32× |
| Striped Blue (black bands) | 25,000× | 1.8× | 1,000× | 4× | 1.6× | 64× |
| Striped Purple (red bands) | 125,000× | 1.9× | 2,000× | 5× | 1.7× | 128× |

Purple creatures appear 25% larger and retain their original collision size. On Expert, watch for gold projectile paths and red strike circles. Step out of the Demon’s one-tile swing or dodge along the gaps in the Skeleton’s three-way volley.

### Auras

Room prices use integer multiplication. Multiply the gray price by rarity and by each named aura before checking affordability. A red Champion Demon costs 1 × 5 × 5 = 25. It enters as Orange and rolls for 5 × 4 = 20 Blood before difficulty bonuses. Champion rolls always leave room for promotion.

Champion rooms can spend five threat on a Champion early. Other auras begin in round 6. At most one aura applies before round 16, then at most two different auras. Each has a dark outline, colored particles and a label. All seven have a loot multiplier of 1×.

| Modifier | Cost | Appearance and response |
| --- | ---: | --- |
| Champion | 5× | Gold beads / +1 rarity and 5× promoted loot |
| Enraged | 3× | Orange flame / 20% faster, burning strike zones |
| Windbound | 2× | White spiral / leave the pull ring or take cover |
| Armored | 3× | Bronze / front hits quartered. Flank or bait a miss |
| Frost | 2× | Cyan / avoid the slowing trail |
| Vampiric | 3× | Crimson / heals up to 1 HP per damaging hit |
| Unstable | 3× | Violet / step between linked lightning marks |

Windbound checks line of sight before pulling. A missed bash or rear hit opens armor briefly. Vampiric healing stops at maximum HP. Unstable strikes the marked circles in sequence, leaving gaps between them.

### Milestone bosses

Every fifth round ends in a sealed arena. Entering brings the party and all active enemies inside. From round 6 onward, each base threat digit adds 100% of base boss HP. A further bonus of 20% per digit applies to both that HP total and boss damage, including rematches. The table shows Normal debut HP with this scaling. A Rematch room brings back a defeated boss with rarity when affordable. Other rooms can still roll weaker echoes.

| Round | Boss | HP | Gray echo cost | Telegraph and response |
| ---: | --- | ---: | ---: | --- |
| 5 | The Enraged Demon | 75 | 7 | Leave the axe arc and dodge the fan. |
| 10 | Slime Kings | 2 700 shared | 18 | Dodge the landing rings, then move between the returning projectiles. |
| 15 | Bone Emperor | 2 025 | 55 | Watch for reversing volleys and crossfire. |
| 20 | The Forgotten Knight | 3 600 | 250 | Flank after a charge and anticipate a follow-up dash. |
| 25 | Dungeon Heart | 5 775 | 1,600 | Weave between staggered vents and pulses. |
| 30 | The Abyss Lord | 8 640 | 12,000 | Avoid the leap after the vents. |

From the Slime Kings onward the fights change at 75%, 50%, 25% and 15% on all difficulties. The twins split into four faster slimes at half health and merge at the center at one quarter. The last 15% floods the floor and halves movement speed. Landings deal triple damage and stun players in range for one second. Each landing sends out 16 two-tile balls for 5 base damage each. Wall impacts split them into two returning shots for 3 base damage each.

Run `python -m unittest` from the repository root after installing the requirements.

## Rooms and secrets

Each hallway has two open side rooms. One holds a chest. In the other, **Thamiel** floats in meditation. Step inside its glowing ring to wake it and bring all surviving players into the room. The gate locks until the demon dies. You can skip the fight and keep exploring.

Thamiel starts with 20, 30, 50 or 75 HP by difficulty before rarity scaling. It calls two guards immediately, then adds a guard every six seconds up to four live guards. Step outside the slam circle or stand between the six fireball paths. Both attacks deal 2 base damage. Thamiel rolls rarity only when awakened. Normal rarity multipliers apply. Every colored slam also summons four bats of the same rarity.

| Current threat | Minimum rarity | Possible upgrade |
| --- | --- | --- |
| 1–99 | Gray | Red |
| 100–999 | Red | Orange |
| 1,000–9,999 | Orange | Yellow |
| 10,000–99,999 | Yellow | Blue |
| 100,000–199,999 | Blue | Purple |
| 200,000–399,999 | Purple | Striped Blue |
| 400,000–799,999 | Striped Blue | Striped Purple |
| 800,000+ | Striped Purple | — |

The upgrade chance starts at 20% and rises linearly toward 100% as threat approaches the next threshold. At exactly 100 threat, Thamiel has an 80% chance of red and a 20% chance of orange.

**Orrin, the Last Echo** awaits behind the portal left by Orange or higher Thamiel. Press Bomb on the portal to take the party to the dark, eleven-tile-wide arena. Orrin and the three-tile Void Sentries inherit Thamiel’s rarity. Two sentries join at 75% and two at 50%. Dodge their 1.5-second swings. At 25%, watch for alternating cardinal and diagonal volleys. Pick up the Void Shard to return. Its bearer gains a violet aura and double the Crucifix damage bonus.

**Sacred Crucifix** drops once per Thamiel defeat, regardless of rarity. The closest eligible player in pickup range gains Holy Ascension for the rest of the run. Further pickups become spare Crucifixes visible in My Character and the shop. You can pick it up before choosing a class. Each digit of current threat gives +1 damage to your bombs and class skills, including turrets and mines. At 100 threat the bonus is +3. The HUD shows your current bonus.

| Class | Holy trait |
| --- | --- |
| Demolitionist | Double bomb capacity, +75% damage and red blasts. Fuses last 20% longer (30% with Void Shard). Burst reaches 40% farther, recharges in 5s and instantly detonates all bombs in its circle. |
| Engineer | Turrets fire tracking fireballs for 2 base damage every 0.8s. |
| Knight | Radiant sword reaches 2.6 tiles after the dash, up from 2. |
| Alchemist | Nova reaches one tile farther and slows for two extra seconds. |
| Warden | Shields last one extra second and heal an extra 0.5 HP. |
| Scout | Dash throws a javelin with +35% range and +50% damage. Sprint lasts four seconds and grants one second of protection. |

Wide timber crates occupy two adjacent tiles. A blast on either half breaks the whole crate. Skeleton hits on either half count toward the same two-hit limit.

Galleries add lamps and lighter cover, nests have denser crates and cloisters have recessed edges. Webs and vents come from enemy attacks. Leave the warning ring before the attack lands.

Each round contains 1–3 secrets in separate rooms. Dead ends get priority and the final room never hosts a secret. Look for a cracked brick along the left wall and blast it open. The Scout highlights the nearest hidden entrance and identifies its room number. Outside the Merchant, walk onto a labeled ring to claim a reward for your player. The first choice spends that room. None requires a key.

| Room | Reward or challenge |
| --- | --- |
| Treasury | Choose ten coins or three bones. |
| Shrine | Heal two HP or sacrifice one HP for twelve coins. The curse cannot take your last HP. |
| Cache | Heal two HP and receive two bones and two blood. |
| Archive | Keep an Amber relic worth +0.5 maximum HP and heal 0.5 HP. Relics stack for this run. |
| Merchant | Gather all living players inside to open the shop once. Everyone gets personal offers and spends their own resources. Ready up together to resume the same round. |
| Trial | Defeat up to three Demons outside within 15 seconds for 15 coins. They count toward the cap and disappear on timeout. The door stays open. |

### Original vault and Mimic

A secret can contain a vault. Safe chests use normal loot. The chance of a Mimic is 20% on Easy, 35% on Medium and 50% on Hard.

The Mimic pulls all surviving players into the vault and seals the entrance. Dodge the fan of damaging silver coins. Defeating it reopens the vault and awards 40 XP. Open the ruby chest for ruby rewards.

![Mimic firing a silver volley](mimic.png)

## My Character

In Rogue, pause and select **My Character**. At the Forge, press **Tab** or **X / Square**, or click a player's header. The shared screen shows an animated preview, owned ranks, blessings, Amber relics and the current Holy Bonus. Opening it preserves everyone's offers and ready status.

- Switch players with Left and Right or click the arrows beside the player name.
- Use Up and Down, the stick, D-pad or mouse wheel to browse effects across pages. Click a row to inspect it.
- Press Escape or B / Circle to return.

![A Scout inspecting the Sacred Crucifix](character.png)

Gear appears automatically and lasts for the run. There are no slots to manage. Blessings add jewels above the visor. Class upgrades decorate the robot's outfit, from the Knight's sword to the Warden's shield. Heart Iron reinforces the chestplate, and each extra Scout dash charge adds a floating orb. Holy Ascension adds a golden glow, a halo and a crucifix. Equipment art does not change collision size.

## Early blessings and classes

After rounds 1–10 each player picks one of three different blessings. These free choices last until the run ends. You cannot reroll. Repeat picks stack additively across rounds, with limits of one Resolve and two Mastery picks per player. After the second blessing, choose one of six classes. All six are visible together. The choice lasts for the run, with no specialization step. On rounds 5 and 10 the Forge opens after the blessing choice. Later fifth rounds open the Forge directly.

| Blessing | Personal effect |
| --- | --- |
| Might | +1 base damage per hit |
| Fleet | +25% movement speed |
| Vigor | +3 current and maximum HP |
| Haste | +30% dash recharge, skill recovery, turret fire rate and bomb fuse speed |
| Prosperity | +25% loot including coins and materials. Fractional rewards accumulate. Keys, class unlocks and XP are unchanged. |
| Resolve | Take 20% less damage. Offered only until chosen. |
| Mastery | Upgrade your class, including when picked before class selection. |

Each Mastery gives Engineer one more active turret slot and Scout one more dash volley at 0.15-second intervals. The first Knight Mastery replaces the stab with a forward sweep that hits every target in its arc. The second adds a reverse sweep 0.22 seconds later without another lunge. Warden gains 5 percentage points of healing and +25% radius per stack (20% then 25% healing, 3.75 then 4.5 tiles before Sanctuary), Alchemist gains two seconds of frost nova slow and Demolitionist gains one tile of burst radius.

### Classes and active controls

Hold **E** on WASD, **Right Ctrl** on arrows or **X** on a controller. Holding repeats the skill as its cooldown expires. Your HUD shows the control and remaining seconds. Each class gets a passive and one active immediately.

| Class | Passive | Active | Cooldown |
| --- | --- | --- | ---: |
| Demolitionist | +0.5 bomb reach | Burst for 2 damage within 2.5 tiles | 6s |
| Engineer | One extra active bomb | Hold 0.65s to build a turret. It fires for 1 damage every 1.25s within 5.5 tiles | 7s |
| Knight | +10% movement speed | Dash 0.55 tiles and slash one target ahead for 2 damage within two tiles | 1.2s |
| Alchemist | Bombs slow for 1s | Frost nova deals 1 damage and slows for 3s within three tiles | 6s |
| Warden | +1 max HP | Heal yourself and allies within three tiles for 15% of each player’s max HP and shield them for 2s | 9s |
| Scout | +1 tile pickup range and a stone thrown on every dash | Sprint 55% faster for 3s and reveal the secret entrance if present | 8s |

Turrets require their Engineer within three tiles. Turrets and mines last until replaced or the round ends. The default limit is one turret and Minefield allows up to three mines. Devices belong to their builder. A Warden can protect teammates during a retreat, but fallen teammates still return only on the next round.

## Workshop

The Forge opens after rounds 5, 10, 15 and every fifth round thereafter. Each player has a separate panel showing their own inventory, prices and effects. Select a row and confirm, or click it. Everyone must finish their choices and select **Ready** to continue. Confirm again to unready while waiting.

![Personal Rogue shops](shop.png)

### Core shop

Core upgrades require 3 coins and 1 Bone (1 Blood for Vitality), plus a point cost starting at 1 and increasing by 1 for every owned upgrade rank, including loot and chest upgrades. Blast size adds 25% of base reach per rank and Capacity adds one active bomb per rank. Speed adds 10% movement speed per rank. All three share a five-rank cap per upgrade across chest rewards and shop purchases. Vitality adds 1 base HP and Resilience adds 0.3 seconds of hit immunity.

Shop refill adds two random common offers whenever you buy the last rotating item, while stock lasts. Fixed point upgrades can remain unbought. New stock cycles through previews. Selecting a rolling item reveals the stock without spending anything. Far sight, Compass and Loot Magnet only appear in solo play.


### Loot shop

Each player gets up to three offers plus available core upgrades. Without Shop refill, bought loot slots stay empty until the next shop. Each shop has a 15% chance to include a rare offer if eligible.

Restock grants one refresh. Use the reroll control or click the footer to spend it.

All shop upgrades require coins and Bone or Blood. Rare upgrades also require 1 Artifact. Class choices and blessings remain free. For rotating offers, each resource costs its base amount multiplied by 1.25 per owned rank of that upgrade, rounded up after multiplication.

**Combos.** Afterglow adds half a second per rank to bomb slows. Frostbite and Glue use the longer slow. Permafrost extends it further. Catalyst rewards a second hit while the target is slowed. Cold coil lets an Engineer apply Frostbite with turret shots. Arc flash sends Shock to a second neighbor.

#### General loot upgrades

| Upgrade | Effect per rank | Cost | Cap | Requires |
| --- | --- | --- | ---: | --- |
| Blast guard | Ignore player bomb damage | 8 Coin + 1 Bone + 1 Artifact | 1 | — |
| Heart iron | +1 maximum health | 5 Coin + 2 Blood | 3 | — |
| Quick fuse | Bombs burst 0.25 seconds earlier | 4 Coin + 1 Bone | 3 | — |
| Loot Magnet | Draw loot from two more tiles away | 3 Coin + 1 Bone | 2 | — |
| Second wind | Survive one lethal hit per round with 1 HP | 5 Coin + 2 Blood | 1 | — |
| Scavenger | +5% chest bone chance | 3 Coin + 1 Bone | 8 | — |
| Bloodhound | +2% chest blood chance | 4 Coin + 1 Blood | 8 | — |
| Relic sense | +1% artifact chance | 5 Coin + 1 Blood | 8 | — |
| Threat scavenging | +1 budget per threat digit | 5 Coin + 1 Bone | 5 | — |
| Restock | One refresh | 5 Coin + 2 Blood + 1 Artifact | 1 | — |
| Scholar | Earn 25% more XP | 6 Coin + 1 Bone | 1 | — |
| Afterglow | Fire +0.15s and bomb slows +0.5s | 4 Coin + 1 Bone | 2 | — |
| Bone ward | Block the first bone each round | 5 Coin + 1 Bone | 1 | — |
| Siphon | Heal 1 HP every third enemy defeat | 5 Coin + 3 Blood + 1 Artifact | 1 | — |
| Grace | Gain 0.5 seconds of extra hit immunity | 4 Coin + 1 Bone | 2 | — |
| Shatter | Destroy bones caught in blasts | 4 Coin + 1 Bone | 1 | — |
| Frostbite | Slow enemy movement by 45% for 2 seconds | 5 Coin + 1 Bone | 1 | — |
| Rations | Heal one extra HP between rounds | 5 Coin + 1 Blood | 1 | — |
| Shock | Arc 1 damage to a second foe within 3 | 5 Coin + 2 Bone | 1 | — |
| Arc flash | Shock arcs to one more foe | 6 Coin + 1 Bone | 1 | Shock |
| Glue | Bombs slow for 1.5s | 3 Coin + 1 Bone | 1 | — |
| Pulse | Bombs stun small foes for 0.35s | 5 Coin + 3 Blood | 1 | — |
| Echo | Lingering bombs deal +0.5 damage | 6 Coin + 1 Bone | 1 | Afterglow |
| Permafrost | +1s to bomb slows | 5 Coin + 2 Bone | 1 | Frostbite |
| Tempo | +12% skill cooldown recovery | 5 Coin + 1 Bone | 2 | — |
| Satchel | +1 blood per round | 5 Coin + 2 Bone | 2 | — |
| Plating | +0.25s immunity after damage | 3 Coin + 1 Bone | 2 | — |
| Compass | +0.5 loot pickup range | 2 Coin + 1 Bone | 2 | — |


#### Class upgrades

Scout Scatter costs 6 coins and 1 Bone initially and fires 3, 5 or 7 projectiles across 35°, 48° or 60°. Ricochet costs 5 coins and 2 bones for one bounce. Skewer costs 5 coins and 2 blood for piercing. Long throw costs 9 coins and 1 Bone for +100% range. Heavy throw costs 5 coins and 3 blood for +100% damage.

Unless otherwise listed, each upgrade in the table costs **5 coins and 1 Bone**, caps at **one rank** and requires the listed class. Cold coil also requires Frostbite.

| Class | Upgrade | Effect |
| --- | --- | --- |
| Demolitionist | Pierce | Blast through one crate |
| Demolitionist | Starburst | Add diagonal blast arms |
| Demolitionist | Overcharge | +1 bomb damage |
| Demolitionist | Excavator | 10% bone from blasted crates |
| Demolitionist | Aftershock | Rare, 5 coins + 1 Bone + 1 Artifact. Doubles final Burst damage only. |
| Demolitionist | Wide burst | +1 burst radius |
| Engineer | Clockwork | Halve construction cooldown |
| Engineer | Relay | Increase power radius to five tiles |
| Engineer | Double barrel | Hold skill within one tile of your turret to retrofit it for twice the fire rate |
| Engineer | Twin rigs | Maintain two turrets |
| Engineer | Minefield | Also build a 3 damage mine |
| Engineer | Long barrel | +2 turret reach |
| Engineer | Cold coil | Frostbite also slows turret targets |
| Knight | Tempered edge | +1 slash damage |
| Knight | Lunge | +0.6 dash distance |
| Knight | Cleave | Slash all in front. With Mastery, each swing covers a full circle. |
| Knight | Parry | Invulnerable for 0.3s on slash |
| Knight | Enrage | Each personal kill adds 10% of base sword size and 15% of base damage from the next swing. Kills refresh the 3-second timer. Five stacks give +50% size and +75% damage. Resets each round. |
| Knight | Close guard | Take 30% less damage from enemies within two tiles. |
| Knight | Hold fast | Land a slash with at least two foes within two tiles to heal 0.5 HP once per swing. |
| Knight | Footwork | Slash cooldown falls to 0.9s |
| Alchemist | Transmute | +1 blood each round |
| Alchemist | Distill | Heal +1 HP each round |
| Alchemist | Catalyst | +1 bomb damage vs slowed foes |
| Alchemist | Deep freeze | +2s nova slow |
| Alchemist | Frost ring | +1 nova radius |
| Warden | Sanctuary | +2 healing and shield radius before Mastery |
| Warden | Mending | Shield heals an extra 0.5 HP |
| Warden | Bastion | +1s shield duration |
| Warden | Battle tempo | Shield recipients get double bomb and turret speed and double skill recovery for 3s |
| Warden | Fighting Spirit | Rare, 5 coins + 1 Blood + 1 Artifact + 1 spare Crucifix. Nearest living ally (self if alone) deals double damage, moves 35% faster and takes 75% less damage |
| Warden | Bulwark | +1 more maximum HP |
| Scout | Trail boots | +10% movement speed |
| Scout | Prospector | +1 coin per artifact |
| Scout | Far sight | +1 pickup range |
| Scout | Quickstep | Sprint cooldown falls to 6s |
| Scout | Tripwire | Sprint slows foes within 3 tiles for 2s |

| Player | Select | Buy | Reroll | Ready |
| --- | --- | --- | --- | --- |
| WASD | W / S | Space | R | Enter in co-op |
| Arrows | Up / Down | Right Shift | Slash | Right Ctrl |
| Controller | Stick or D-pad | A | Y | Start |

In solo play Enter confirms the selected option. Each player has their own loot, points, upgrades, class and blessings. Everyone earns XP from defeated enemies. Returning to the main menu or restarting after defeat resets them.
