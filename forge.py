"""Personal progression and active skills for Rogue."""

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
        ("Knight", "Cleave nearby enemies for 2 damage"),
        ("Assassin", "Lunge and hit one enemy for 1 damage"),
    ),
    "Engineer": (
        ("Gunner", "Build one automatic turret"),
        ("Sapper", "Place up to 3 mines that deal 3 damage each"),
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
    ("Second wind", "Survive one lethal hit per round with 1 HP", 1, {"Blood": 2}),
    ("Scavenger", "Double coin pickups", 1, {"Bone": 1, "Coin": 3}),
    ("Scholar", "Earn 25% more XP", 1, {"Coin": 6}),
    ("Afterglow", "Blasts linger 0.15 seconds longer", 2, {"Coin": 4}),
    ("Bone ward", "Block the first bone each round", 1, {"Bone": 1}),
    ("Siphon", "Heal 1 HP every third enemy defeat", 1, {"Blood": 3}),
    ("Grace", "Gain 0.5 seconds of extra hit immunity", 2, {"Point": 1}),
    ("Shatter", "Destroy bones caught in blasts", 1, {"Coin": 4}),
    ("Frostbite", "Slow enemy movement by 45% for 2 seconds", 1, {"Coin": 5}),
    ("Rations", "Heal one extra HP between rounds", 1, {"Coin": 5}),
]
EXTRA = {
    "Miner": ("Excavator", "Your blasts give crates a 50% chance of +1 coin"),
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
    r.choice = min(len(r.offers), r.choice)
    r.message = (
        "Pick your class"
        if not r.job
        else ("Choose a specialization" if not r.path else "Personal upgrades")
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
    if p.build.job == "Engineer":
        p.charge += dt
        if p.charge < 0.65:
            return
        p.charge = 0
        mine = p.build.path == "Sapper"
        own = [device for device in r.devices if device[0] is p]
        if len(own) >= (3 if mine else 1):
            r.devices.remove(own[0])
        r.devices.append([p, p.pos, 0, mine])
        p.cool = (2 if mine else 6) * (0.5 if p.build.ranks["Clockwork"] else 1)
        r.g.sound("forge")
    if p.build.job == "Melee":
        knight = p.build.path == "Knight"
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
                e.hp -= (2 if knight else 1) + p.build.ranks["Tempered edge"]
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
            knight = p.build.path == "Knight"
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


def panels(g):
    n = len(g.seats)
    w = 1280 if n == 1 else 640
    h = 720 if n <= 2 else 360
    for i, b in enumerate(g.run.builds):
        yield b, pg.Rect(i % 2 * w, i // 2 * h, w, h)


def shop_command(g, b, key):
    if b.ready:
        if key in ("done", "buy"):
            b.ready = False
        return
    if key in ("up", "down"):
        b.choice = (b.choice + (1 if key == "down" else -1)) % (len(b.offers) + 1)
    elif key == "reroll":
        roll(b)
    elif key == "done" or (key == "buy" and b.choice == len(b.offers)):
        b.ready = True
        if all(v.ready for v in g.run.builds):
            g.run.next_round()
    elif key == "buy":
        buy(b, b.choice)


def shop_axes(g, moves):
    for seat, b in zip(g.seats, g.run.builds):
        value = moves.get(seat, 0).imag
        axis = 1 if value > 0.55 else -1 if value < -0.55 else 0
        if axis and axis != b.axis:
            shop_command(g, b, "down" if axis > 0 else "up")
        b.axis = axis


def shop_event(g, e, pads):
    if e.type == pg.MOUSEBUTTONDOWN and e.button == 1:
        for b, rect in panels(g):
            if rect.collidepoint(e.pos):
                y = e.pos[1] - rect.centery + 175
                if 85 <= y < 274:
                    b.choice = min(len(b.offers), (y - 85) // 64)
                    shop_command(g, b, "buy")
                elif y >= 280:
                    shop_command(g, b, "reroll")
        return
    if e.type == pg.CONTROLLERBUTTONDOWN and e.instance_id in pads:
        seat = pads[e.instance_id][0]
        action = {0: "buy", 3: "reroll", 6: "done"}.get(e.button)
    elif e.type == pg.KEYDOWN:
        first = {
            pg.K_w: "up",
            pg.K_s: "down",
            pg.K_SPACE: "buy",
            pg.K_r: "reroll",
            pg.K_RETURN: "done",
        }
        second = {
            pg.K_UP: "up",
            pg.K_DOWN: "down",
            pg.K_RSHIFT: "buy",
            pg.K_SLASH: "reroll",
            pg.K_RCTRL: "done",
        }
        seat = "WASD" if e.key in first else "Arrows"
        action = (first | second).get(e.key)
        if len(g.seats) == 1:
            seat = g.seats[0]
            if e.key == pg.K_RETURN:
                action = "buy"
    else:
        return
    if seat in g.seats and action:
        shop_command(g, g.run.builds[g.seats.index(seat)], action)


def workshop(g, text, box):
    from pygame import Color

    for i, (b, rect) in enumerate(panels(g)):
        tint = Color(("#66cbd4", "#ef8266", "#f8cf61", "#bca0ef")[i])
        x, y = rect.center
        y -= 175
        w = min(rect.w - 34, 830)
        box("#242120", x - w // 2, y, w, 349, 12)
        text(
            f"P{i + 1}   /   {g.seats[i]}    •    {b.path or b.job or 'The Forge'}    •    Level {b.level}",
            x,
            y + 24,
            29,
            tint,
        )
        text(
            "    ".join(
                f"{key} {b.bag[key]}"
                for key in ["Point", "Coin", "Bone", "Blood", "Artifact"]
            ),
            x,
            y + 53,
            21,
        )
        if b.ready:
            text("READY", x, y + 145, 43, tint)
            text("Waiting for the others. Confirm to return.", x, y + 195, 22)
            continue
        for j, (name, desc, cap, cost) in enumerate(
            b.offers + [("Ready", "Continue when everyone is ready", 1, {})]
        ):
            active = j == b.choice
            yy = y + 85 + 64 * j
            col = "#211c16" if active else "#ffedcf"
            box(tint if active else "#4c4035", x - w // 2 + 12, yy, w - 24, 57, 9)
            price = " + ".join(f"{v} {k}" for k, v in cost.items())
            text(
                name + (f"    {b.ranks[name]}/{cap}     {price}" if price else ""),
                x,
                yy + 17,
                24,
                col,
            )
            text(desc, x, yy + 40, 20, col)
        text(b.message, x, y + 290, 21, tint)
        controls = {
            "WASD": "W/S   Space buy   R reroll",
            "Arrows": "Arrows   Right Shift buy   / reroll",
        }
        text(
            controls.get(g.seats[i], "Stick   A buy   Y reroll   Start ready"),
            x,
            y + 322,
            22,
        )


def guide_pages():
    pages = {"Bombs": [], "Survival": [], "Loot & speed": []}
    for name, effect, cap, cost in BASE:
        if name in {
            "Blast guard",
            "Heart iron",
            "Second wind",
            "Bone ward",
            "Siphon",
            "Grace",
            "Rations",
        }:
            group = "Survival"
        elif name in {"Speed", "Lodestone", "Scavenger", "Scholar"}:
            group = "Loot & speed"
        else:
            group = "Bombs"
        price = " + ".join(
            f"{n} {k.lower()}" + ("s" if n > 1 and k != "Blood" else "")
            for k, n in cost.items()
        )
        pages[group].append((name, effect, price, str(cap)))
    pages["Classes"] = [
        (name, effect, job, "1") for job, (name, effect) in EXTRA.items()
    ]
    pages["Paths"] = [
        (name, effect, job, "-")
        for job, paths in PATHS.items()
        for name, effect in paths
    ]
    pages["Classic"] = [
        ("+   Capacity", "Place one more bomb at a time", "Crate", "-"),
        ("R   Range", "Extend blast reach by one tile", "Crate", "-"),
        (">>   Speed", "Move faster until you reach the speed limit", "Crate", "-"),
    ]
    return pages
