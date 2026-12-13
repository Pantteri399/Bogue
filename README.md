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

G toggles the original synthesized guitar loop, Drift. M mutes or restores all audio. Keep the audio folder alongside bogue.py.

Bogue starts fullscreen with a 16:9 layout. Press F11 to toggle windowed mode. Other screen shapes use black bars to keep the picture proportional. In Classic, crates fill 75% of available floor outside protected start areas.

## Rogue — Ascent

![Round five in Rogue](ascent.png)

Choose a shared class with Up or Down in the lobby. Left and Right set difficulty. Bring one to four local players. There are no bot teammates.

Breach the wall and move all survivors to the green exit. The camera follows the group vertically. Stay within eight rows of one another. Each new round restores one HP to survivors and returns fallen teammates with three HP. Losing the whole party ends the run and resets progress on retry.

Enemies cross planted bombs freely. Demons bite, skeletons throw bones that crack a crate on the first hit and break it on the second, and only slimes hop square by square. Every fifth round, defeat the Big Demon before leaving. Dodge its marked axe swing and watch for reinforcements.

| Enemy | Shared XP | Loot |
| --- | ---: | --- |
| Slime | 6 | Artifact chance of 1% / 3% / 5% on Easy / Normal / Hard |
| Demon | 10 | Blood |
| Skeleton | 16 | Bone |
| Big Demon | 45 | Blood |

XP is credited on defeat. Each level gives one point. The first level costs 20 XP and each subsequent level costs five more. Walk over drops to collect them before leaving. Crates drop coins. Artifacts grant five coins and one bonus point.

## Workshop

![Rogue workshop](shop.png)

The shop opens after rounds 5, 10, 15 and so on. Select with Up / Down and buy with A or Enter, or click a row. Select Continue or press controller Start to leave. Purchases apply to the entire team from the next round. Unspent points and loot carry forward within the run.

| Upgrade | Cost per rank | Maximum |
| --- | --- | --- |
| Blast size | 1 point | 8 ranks, +25% of base reach each, up to 3 squares |
| Capacity | 1 point | 4 ranks, up to 5 active bombs per player |
| Speed | 1 point | 5 ranks, up to +50% |
| Blast guard | 3 points | 1 rank, immunity to bomb damage only |

Miner can buy Pierce to pass through crates within blast range and Overcharge for double enemy damage. Alchemist can buy Starburst for diagonal blast arms and Distill for extra recovery. Each class spends coins and monster drops.
