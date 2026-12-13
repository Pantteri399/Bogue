"""Team progression and active skills for Rogue."""

import math
import random
import pygame as pg

PATHS = {
    "Miner": (
        ("Driller", "Pierce one crate and extend the blast"),
        ("Blaster", "Double bomb damage against enemies"),
    ),
    "Alchemist": (
        ("Pyromancer", "Add four diagonal blast arms"),
        ("Apothecary", "Heal an extra HP every round"),
    ),
    "Melee": (
        ("Knight", "Hold X to swing a wide cleaving sword"),
        ("Assassin", "Hold X for swift lunging dagger strikes"),
    ),
    "Engineer": (
        ("Gunner", "Hold X to build an automatic turret"),
        ("Sapper", "Hold X to lay proximity mines"),
    ),
}
BASE = [
    ("Blast size", "+25% of base reach", 8, {"Point": 1}),
    ("Capacity", "+1 active bomb", 4, {"Point": 1}),
    ("Speed", "+10% movement speed", 5, {"Point": 1}),
    ("Blast guard", "Ignore all bomb damage", 1, {"Point": 3}),
    ("Heart iron", "+1 maximum health", 3, {"Point": 1}),
    ("Quick fuse", "Bombs burst 0.25 seconds earlier", 3, {"Coin": 4}),
    ("Lodestone", "Draw loot from two more tiles away", 2, {"Coin": 3}),
    ("Second wind", "Survive a lethal hit once per round", 1, {"Blood": 2}),
    ("Scavenger", "Collect double coins", 1, {"Bone": 1, "Coin": 3}),
    ("Scholar", "Earn 25% more XP", 1, {"Coin": 6}),
    ("Afterglow", "Blasts linger 0.15 seconds longer", 2, {"Coin": 4}),
    ("Bone ward", "Block the first bone each round", 1, {"Bone": 1}),
    ("Siphon", "Heal on every third kill", 1, {"Blood": 3}),
    ("Grace", "Gain 0.5 seconds of extra hit immunity", 2, {"Point": 1}),
    ("Shatter", "Destroy bones caught in blasts", 1, {"Coin": 4}),
    ("Frostbite", "Bomb hits slow enemies for 2 seconds", 1, {"Coin": 5}),
    ("Rations", "Heal one extra HP between rounds", 1, {"Coin": 5}),
]
EXTRA = {
    "Miner": ("Excavator", "Crates sometimes yield extra coins"),
    "Alchemist": ("Transmute", "Gain one blood per round"),
    "Melee": ("Tempered edge", "Deal +1 melee damage"),
    "Engineer": ("Clockwork", "Halve construction cooldowns"),
}


def roll(r, slot=None):
    if not r.job:
        old = {o[0] for o in r.offers}
        pool = [k for k in PATHS if k not in old]
        r.offers = [
            (k, " or ".join(a for a, b in PATHS[k]), 1, {})
            for k in random.sample(pool, 2)
        ]
    elif not r.path:
        r.offers = [(k, d, 1, {}) for k, d in PATHS[r.job]]
    else:
        pool = BASE + [(*EXTRA[r.job], 1, {"Coin": 5})]
        pool = [o for o in pool if r.ranks[o[0]] < o[2] and o not in r.offers]
        if slot is None:
            r.offers = random.sample(pool, min(2, len(pool)))
        elif pool:
            r.offers[slot] = random.choice(pool)
        else:
            r.offers.pop(slot)
        if len(r.offers) < 2:
            remaining = [
                o
                for o in BASE + [(*EXTRA[r.job], 1, {"Coin": 5})]
                if r.ranks[o[0]] < o[2] and o not in r.offers
            ]
            r.offers += remaining[: 2 - len(r.offers)]
    r.g.choice = min(len(r.offers), r.g.choice)
    r.message = (
        "Pick your class"
        if not r.job
        else ("Choose a specialization" if not r.path else "Upgrades apply to the team")
    )


def buy(r, i):
    if not 0 <= i < len(r.offers):
        return False
    name, _, cap, cost = r.offers[i]
    if r.ranks[name] >= cap or any(r.bag[k] < v for k, v in cost.items()):
        r.message = "Not enough resources"
        r.g.sound(180)
        return False
    r.g.sound("forge")
    if not r.job:
        r.job = name
        roll(r)
    elif not r.path:
        r.path = name
        passive = {
            "Driller": "Pierce",
            "Blaster": "Overcharge",
            "Pyromancer": "Starburst",
            "Apothecary": "Distill",
        }
        if name in passive:
            r.ranks[passive[name]] = 1
        roll(r)
        r.message = name + " unlocked"
    else:
        r.bag.subtract(cost)
        r.ranks[name] += 1
        roll(r, i)
        r.message = name + " upgraded"
    return True


def action(r, p, dt, down):
    p.cool = max(0, p.cool - dt)
    if not down or p.cool or not p.alive:
        p.charge = 0
        return
    if r.job == "Engineer":
        p.charge += dt
        if p.charge < 0.65:
            return
        p.charge = 0
        mine = r.path == "Sapper"
        own = [device for device in r.devices if device[0] is p]
        if len(own) >= (3 if mine else 1):
            r.devices.remove(own[0])
        r.devices.append([p, p.pos, 0, mine])
        p.cool = (2 if mine else 6) * (0.5 if r.ranks["Clockwork"] else 1)
        r.g.sound("forge")
    if r.job == "Melee":
        knight = r.path == "Knight"
        p.cool = 0.78 if knight else 0.4
        reach = 2 if knight else 1.65
        nearby = sorted(
            [e for e in r.foes if abs(e.pos - p.pos) < reach and r.line(p.pos, e.pos)],
            key=lambda e: abs(e.pos - p.pos),
        )
        d = (nearby[0].pos - p.pos if nearby else p.facing) or -1j
        d /= abs(d)
        if not knight:
            r.g.walk(p, 0.42 * d)
        for e in nearby:
            if ((e.pos - p.pos) * d.conjugate()).real >= -0.2:
                e.hp -= (2 if knight else 1) + r.ranks["Tempered edge"]
                if not knight:
                    break
        p.slash = 0.22
        p.aim = d
        r.g.sound("slash")


def devices(r, dt):
    r.beams = [(a, b, t - dt) for a, b, t in r.beams if t > dt]
    for device in r.devices[:]:
        owner, z, t, mine = device
        device[2] -= dt
        if t > 0:
            continue
        targets = [
            e
            for e in r.foes
            if abs(e.pos - z) < (1.1 if mine else 5.5) and r.line(z, e.pos)
        ]
        if not targets:
            continue
        if mine:
            for e in r.foes:
                if abs(e.pos - z) < 2.3:
                    e.hp -= 3
            r.devices.remove(device)
            r.g.sound(110)
            for d in (1, -1):
                r.effects.append((z, d, 0.35))
        else:
            e = min(targets, key=lambda e: abs(e.pos - z))
            e.hp -= 1
            r.beams.append((z, e.pos, 0.14))
            device[2] = 1.25
            r.g.sound(370)


def paint(r, s, xy):
    for p, z, t, mine in r.devices:
        x, y = xy(z)
        pg.draw.circle(s, "#171922", (x, y), 19)
        pg.draw.circle(s, "#ba8856", (x, y), 15)
        if not mine:
            pg.draw.rect(s, "#728897", (x - 13, y - 17, 26, 23), border_radius=5)
            pg.draw.line(s, "#263543", (x, y), (x, y - 30), 10)
        pg.draw.circle(s, "#ff6553" if mine else "#76ffe5", (x, y), 6)
    for a, b, t in r.beams:
        pg.draw.line(s, "#a4fff9", xy(a), xy(b), 5)
    for p in r.alive():
        if p.slash:
            knight = r.path == "Knight"
            angle = (0.11 - p.slash) * 12 if knight else 0
            d = p.aim * complex(math.cos(angle), math.sin(angle))
            h = p.pos + d * 0.46
            tip = p.pos + d * (1.9 if knight else 1.55)
            pg.draw.polygon(
                s, "#d4f4ff", [xy(h + 0.11j * d), xy(tip), xy(h - 0.11j * d)]
            )
            pg.draw.line(s, "#e8ad51", xy(h + 0.19j * d), xy(h - 0.19j * d), 6)
            if knight:
                points = [
                    xy(
                        p.pos
                        + 1.9 * d * complex(math.cos(i * 0.05), math.sin(i * 0.05))
                    )
                    for i in range(-15, 1)
                ]
                pg.draw.lines(s, "#97dbdf", False, points, 4)
        if p.charge:
            x, y = xy(p.pos)
            pg.draw.arc(
                s, "#77ead9", (x - 35, y - 35, 70, 70), 0, math.tau * p.charge / 0.65, 6
            )


def row(i):
    return pg.Rect(154, 212 + 134 * i, 972, 114)


def workshop(g, text, box):
    r = g.run
    gold = "#efc981"
    cream = "#eee0bf"
    text(f"ROUND {r.round}   /   THE FORGE", 640, 57, 51, gold)
    text(
        f"{r.job or 'Unbound'}   /   {r.path or 'Choose a path'}      •      Level {r.level}     {r.xp} / {r.threshold} XP",
        640,
        114,
        28,
        cream,
    )
    text(
        "       ".join(
            f"{key}  {r.bag[key]}"
            for key in ["Point", "Coin", "Blood", "Bone", "Artifact"]
        ),
        640,
        166,
        26,
        gold,
    )
    for i, (name, desc, limit, cost) in enumerate(r.offers):
        a = row(i)
        active = i == g.choice
        color = "#261c16" if active else cream
        box(gold if active else "#494033", *a, 12)
        text(name, a.x + 159, a.centery, 38, color)
        text(desc, a.x + 516, a.centery - 13, 25, color)
        text(
            f"Rank {r.ranks[name]} / {limit}" if cost else "Permanent for this run",
            a.x + 516,
            a.centery + 20,
            21,
            color,
        )
        text(
            " + ".join(
                f"{v} {k}{'s' if v > 1 and k != 'Blood' else ''}"
                for k, v in cost.items()
            )
            or "FREE",
            a.x + 863,
            a.centery,
            25,
            color,
        )
    i = len(r.offers)
    a = row(i)
    box(gold if g.choice == i else "#32463f", a.x, a.y, a.w, 70, 10)
    text(
        f"Continue to round {r.round + 1}",
        640,
        a.y + 35,
        28,
        "#211c14" if g.choice == i else cream,
    )
    text(r.message, 640, 604, 27, gold)
    text(
        "Up / Down    •    A / Enter to buy    •    Y / R to reroll free    •    Start to leave",
        640,
        664,
        23,
        cream,
    )
