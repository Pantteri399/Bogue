"""Read-only, shared Rogue character sheet."""

import pygame as pg
import forge
import alchemy

GOLD = "#ffda79"
MUTED = "#c6bda8"
PAPER = "#fff4dd"
INK = "#191820"
BACK = pg.Rect(1065, 33, 160, 40)
ROWS = 8


def attacks(run, b):
    skill = {"Knight": "Slash", "Engineer": "Turret shot", "Scout": "Sprint",
             "Demolitionist": "Burst", "Warden": "Sanctuary"}
    yield "Bomb", forge.bomb_damage(run, b)
    if b.job == "Alchemist":
        yield "Poison per tick", alchemy.damage(run, b)
        yield "Poison DPS", alchemy.damage(run, b) * alchemy.ticks(b)
    else:
        yield "Ability / " + skill.get(b.job, "Stick"), forge.skill_damage(run, b)
    yield "Dash throw" if b.job == "Scout" else "Dash", forge.dash_damage(run, b)
    if b.ranks["Catalyst"]:
        yield "Bomb vs slowed", forge.bomb_damage(run, b, True)
    if b.ranks["Shock"]:
        yield "Shock arc", forge.hit_damage(run, b, 1)
    if b.ranks["Minefield"]:
        yield "Mine", forge.hit_damage(run, b, 3)


def inventory(run, b):
    rows = [
        (
            "Class",
            b.job or "Unbound",
            "",
            forge.CLASSES.get(b.job, "Choose a class after round two."),
        )
    ]
    for name, value in attacks(run, b):
        desc = (f"{alchemy.ticks(b)} ticks per second per pool, before defenses."
                if name.startswith("Poison") else "Per hit before enemy defenses. Includes current buffs.")
        rows.append(("Damage", name, f"{round(value, 2):g}", desc))
    if b.holy:
        rows.append(
            (
                "Void" if b.void else "Holy",
                "Void Shard" if b.void else "Sacred Crucifix",
                f"+{forge.bonus(run, b)}",
                "Holy Ascension   /   "
                + forge.HOLY_TRAITS.get(
                    b.job, "Your class trait unlocks with your class."
                ),
            )
        )
    if b.bag["Crucifix"]:
        rows.append(("Relic", "Crucifix", f'x{b.bag["Crucifix"]}', "Spare for shop upgrades"))
    if b.ranks["Amber"]:
        rows.append(
            ("Relic", "Amber", f'x{b.ranks["Amber"]}', "+0.5 maximum HP per relic")
        )
    for name in sorted(set(b.blessings)):
        rows.append(("Blessing", name, f"x{b.blessings.count(name)}", forge.blessing_text(b, name)))
    for group, pool in (
        ("Core", forge.CORE),
        ("Class gear", forge.EXTRA.get(b.job, [])),
        ("Loot", forge.LOOT),
    ):
        for name, desc, cap, _ in pool:
            rank = b.ranks[name]
            if rank:
                rows.append((group, name, f"{rank}/{cap}", desc))
    return rows


def show(g, seat=None):
    g.sheet_return = g.mode
    g.sheet_player = g.seats.index(seat) if seat in g.seats else 0
    g.sheet_index = 0
    g.mode = "Character"


def move(g, side=0, step=0):
    if side:
        g.sheet_player = (g.sheet_player + side) % len(g.seats)
        g.sheet_index = 0
    elif step:
        b = g.run.builds[g.sheet_player]
        g.sheet_index = (g.sheet_index + step) % len(inventory(g.run, b))


def event(g, e):
    if e.type == pg.KEYDOWN:
        if e.key in (pg.K_ESCAPE, pg.K_TAB, pg.K_RETURN, pg.K_BACKSPACE):
            g.mode = g.sheet_return
        elif e.key in (pg.K_LEFT, pg.K_a, pg.K_RIGHT, pg.K_d):
            move(g, side=1 if e.key in (pg.K_RIGHT, pg.K_d) else -1)
        elif e.key in (pg.K_UP, pg.K_w, pg.K_DOWN, pg.K_s):
            move(g, step=1 if e.key in (pg.K_DOWN, pg.K_s) else -1)
    elif e.type == pg.CONTROLLERBUTTONDOWN and e.button in (1, 2, 6):
        g.mode = g.sheet_return
    elif e.type == pg.MOUSEWHEEL:
        move(g, step=-e.y)
    elif e.type == pg.MOUSEBUTTONDOWN and e.button == 1:
        x, y = e.pos
        if BACK.collidepoint(e.pos):
            g.mode = g.sheet_return
        elif 60 < x < 475 and 114 < y < 185:
            move(g, side=1 if x > 265 else -1)
        elif 510 < x < 1210 and 153 <= y < 153 + ROWS * 47:
            idx = g.sheet_index // ROWS * ROWS + (y - 153) // 47
            if idx < len(inventory(g.run, g.run.builds[g.sheet_player])):
                g.sheet_index = idx


def draw(s, g, robot, colors, font):
    i = g.sheet_player
    b = g.run.builds[i]
    tint = colors[i]
    items = inventory(g.run, b)
    idx = g.sheet_index
    start = idx // ROWS * ROWS

    def label(msg, x, y, size, color=PAPER, width=660, center=False):
        while font(size).size(msg)[0] > width and size > 14:
            size -= 1
        im = font(size).render(msg, True, color)
        s.blit(
            im, im.get_rect(center=(x, y)) if center else im.get_rect(midleft=(x, y))
        )

    def panel(color, x, y, w, h):
        pg.draw.rect(s, color, (x, y, w, h), border_radius=12)

    panel(INK, 32, 20, 1216, 680)
    label("MY CHARACTER", 62, 55, 43, GOLD)
    label(f"ROUND {g.run.round}   /   ROGUE", 380, 56, 24, MUTED)
    panel("#443b36", *BACK)
    label("Back   /   B", *BACK.center, 25, center=True)
    panel("#282631", 60, 99, 412, 526)
    label(
        f"P{i+1}     {g.seats[i]}     /     Lv {b.level}", 266, 148, 30, tint, 300, True
    )
    if len(g.seats) > 1:
        for x, arrow in ((90, "<"), (442, ">")):
            label(arrow, x, 148, 40, tint, center=True)
    for radius, c in [(173, "#34313c"), (162, "#211f29")]:
        pg.draw.circle(s, c, (266, 358), radius)
    player = g.players[i]
    label(f"{player.hp:g} / {b.maxhp:g} HP", 266, 195, 25, GOLD, center=True)
    robot(s, 266, 394, i, 4, build=b)
    label(b.job or "Unbound", 266, 551, 41, tint, center=True)
    status = (
        f"{'Void' if b.void else 'Holy'} Bonus   +{forge.bonus(g.run, b)} damage"
        if b.holy
        else " / ".join(
            [
                f"{len(b.blessings)} blessings",
                f"{sum(v > 0 for v in b.ranks.values())} upgrades",
            ]
        )
    )
    label(status, 266, 590, 25, GOLD if b.holy else MUTED, center=True)
    label("DAMAGE & EQUIPMENT", 515, 122, 28, GOLD)
    label(f"{idx+1}  /  {len(items)}", 1110, 122, 25, MUTED)
    for j, (group, name, rank, _) in enumerate(items[start : start + ROWS]):
        y = 153 + j * 47
        active = start + j == idx
        panel(tint if active else "#2b2932", 510, y, 700, 42)
        label(group.upper(), 530, y + 22, 21, INK if active else MUTED)
        label(name, 716, y + 22, 28, INK if active else PAPER)
        label(rank, 1120, y + 22, 25, INK if active else GOLD)
    panel("#39322e", 510, 539, 700, 86)
    label(items[idx][1], 530, 562, 25, GOLD)
    label(items[idx][3], 530, 597, 25)
    label(
        "Left / Right   Switch player      Up / Down   Inspect      Esc / B   Back",
        640,
        662,
        25,
        MUTED,
        1100,
        True,
    )
