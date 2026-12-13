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

![The Big Demon preparing a slam in Rogue](ascent.png)

Play alone or in local co-op with up to four people. Blast openings through five barricades, then get every surviving player to the green exit at the north end. The vertical camera follows the average position of the surviving players. Stay within eight rows of one another. There is no timer. Each robot starts with five health and takes damage from blasts, including friendly ones.

- Demons chase and bite. Both demon types leave blood.
- Slimes hop and sometimes hesitate at narrow gaps. Artifact chances are 1% on Easy, 3% on Normal and 5% on Hard. An artifact increases every survivor’s blast range by one.
- Skeletons throw bones. The first hit cracks a crate and the second breaks it. Defeated skeletons drop bones.
- Big Demons smash crates, call reinforcements and swing an axe across a two-square semicircle. Dodge the marked area before the swing lands.
- Burrowers advance in short bursts and drop coins.

Walk over loot to collect it. Coins, blood and bones are shared run totals. They have no spending or crafting system yet. Crates always leave coins. Restarting resets the run.
