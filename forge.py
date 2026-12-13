"""Personal progression and active skills for Rogue."""

from dataclasses import dataclass
import math
import random
import pygame as pg

import tactics
import encounters as enc

CLASSES = {
    "Demolitionist": "+0.5 blast reach / burst nearby foes for 2 (6s)",
    "Engineer": "+1 bomb / build auto turret (7s)",
    "Knight": "+10% speed / dash and slash for 2 (1.2s)",
    "Alchemist": "Bombs slow 1s / frost nova for 1, slow 3s (6s)",
    "Warden": "+1 HP / shield nearby party for 2s (9s)",
    "Scout": "Throw a stone on dash / sprint and reveal secrets (8s)",
}

HOLY_TRAITS = {
    "Demolitionist": "Burst radius +40% and cooldown reduced to 5s",
    "Engineer": "Fire turret shoots every 0.8s for 2 base damage",
    "Knight": "Radiant sword reaches 30% farther",
    "Alchemist": "Nova reaches 1 tile farther and slows for 2s longer",
    "Warden": "Shields last 1s longer and heal another 0.5 HP",
    "Scout": "Javelin on dash / sprint 4s with 1s protection",
}

TRAITS = {
    "Demolitionist": [
        ("Pierce", "Blast through one crate"),
        ("Starburst", "Add diagonal blast arms"),
        ("Overcharge", "+1 bomb damage"),
        ("Excavator", "50% extra coin from blasted crates"),
        ("Wide burst", "+1 burst radius"),
    ],
    "Engineer": [
        ("Clockwork", "Halve construction cooldown"),
        ("Twin rigs", "Maintain two turrets"),
        ("Minefield", "Also build a 3 damage mine"),
        ("Long barrel", "+2 turret reach"),
        ("Cold coil", "Frostbite also slows turret targets"),
    ],
    "Knight": [
        ("Tempered edge", "+1 slash damage"),
        ("Lunge", "+0.6 dash distance"),
        ("Cleave", "Slash all in front"),
        ("Parry", "Invulnerable for 0.3s on slash"),
        ("Footwork", "Slash cooldown falls to 0.9s"),
    ],
    "Alchemist": [
        ("Transmute", "+1 blood each round"),
        ("Distill", "Heal +1 HP each round"),
        ("Catalyst", "+1 bomb damage vs slowed foes"),
        ("Deep freeze", "+2s nova slow"),
        ("Frost ring", "+1 nova radius"),
    ],
    "Warden": [
        ("Sanctuary", "+2 shield radius"),
        ("Mending", "Shield heals 0.5 HP"),
        ("Bastion", "+1s shield duration"),
        ("Rebuke", "Shield deals 1 to nearby foes"),
        ("Bulwark", "+1 more maximum HP"),
    ],
    "Scout": [
        ("Trail boots", "+10% movement speed"),
        ("Prospector", "+1 coin per artifact"),
        ("Far sight", "+1 pickup range"),
        ("Quickstep", "Sprint cooldown falls to 6s"),
        ("Tripwire", "Sprint slows foes within 3 tiles for 2s"),
    ],
}
EXTRA = {
    job: [(name, desc, 1, {"Coin": 5}) for name, desc in rows]
    for job, rows in TRAITS.items()
}
SCOUT_DASH = [
    ("Dash cooldown", "Recharge in 2s, then 1s (base 3s)", 2, {"Coin": 4}),
    ("Dash charge", "Store 2 charges, then 3", 2, {"Coin": 4}),
    ("Dash distance", "Dash 25% farther, then 40% total", 2, {"Coin": 4}),
]
EXTRA["Scout"].extend(SCOUT_DASH)
REQUIRES = {
    "Cold coil": "Frostbite",
    "Permafrost": "Frostbite",
    "Arc flash": "Shock",
    "Echo": "Afterglow",
}


def eligible(b, name):
    return name not in REQUIRES or b.ranks[REQUIRES[name]] > 0


def control(seat):
    return {"WASD": "E", "Arrows": "R Ctrl"}.get(seat, "X")


CORE = [
    ("Blast size", "+25% of base reach", 1, {"Point": 1}),
    ("Capacity", "+1 active bomb", 1, {"Point": 1}),
    ("Speed", "+10% movement speed", 1, {"Point": 1}),
]
LOOT = [
    ("Blast guard", "Ignore player bomb damage", 1, {"Coin": 8, "Bone": 2}),
    ("Heart iron", "+1 maximum health", 3, {"Blood": 2}),
    ("Quick fuse", "Bombs burst 0.25 seconds earlier", 3, {"Coin": 4}),
    ("Lodestone", "Draw loot from two more tiles away", 2, {"Coin": 3}),
    ("Second wind", "Survive one lethal hit per round with 1 HP", 1, {"Blood": 2}),
    ("Scavenger", "Double coin pickups", 1, {"Bone": 1, "Coin": 3}),
    ("Scholar", "Earn 25% more XP", 1, {"Coin": 6}),
    ("Afterglow", "Fire +0.15s and bomb slows +0.5s", 2, {"Coin": 4}),
    ("Bone ward", "Block the first bone each round", 1, {"Bone": 1}),
    ("Siphon", "Heal 1 HP every third enemy defeat", 1, {"Blood": 3}),
    ("Grace", "Gain 0.5 seconds of extra hit immunity", 2, {"Coin": 4}),
    ("Shatter", "Destroy bones caught in blasts", 1, {"Coin": 4}),
    ("Frostbite", "Slow enemy movement by 45% for 2 seconds", 1, {"Coin": 5}),
    ("Rations", "Heal one extra HP between rounds", 1, {"Coin": 5}),
]
LOOT += [
    ("Shock", "Arc 1 damage to a second foe within 3", 1, {"Bone": 2}),
    ("Arc flash", "Shock arcs to one more foe", 1, {"Coin": 6}),
    ("Glue", "Bombs slow for 1.5s", 1, {"Coin": 3}),
    ("Pulse", "Bombs stun small foes for 0.35s", 1, {"Blood": 3}),
    ("Echo", "Lingering bombs deal +0.5 damage", 1, {"Coin": 6}),
    ("Permafrost", "+1s to bomb slows", 1, {"Bone": 2}),
    ("Tempo", "+12% skill cooldown recovery", 2, {"Coin": 5}),
    ("Satchel", "+1 blood per round", 2, {"Bone": 2}),
    ("Plating", "+0.25s immunity after damage", 2, {"Coin": 3}),
    ("Compass", "+0.5 loot pickup range", 2, {"Coin": 2}),
]
BASE = CORE + LOOT
BLESSINGS = {
    "Fleet": "+5% movement speed",
    "Spark": "+12.5% base blast reach",
    "Vigor": "+0.5 maximum HP",
    "Haste": "Skills recover 10% faster, fuses shorten by 0.1s",
    "Fortune": "10% chance of extra coin, blood or bone on pickup",
    "Insight": "+10% XP",
    "Renewal": "Heal an extra 0.5 HP between rounds",
    "Prosperity": "Earn 1.25x coins from all sources",
    "Reserve": "One extra bomb beyond capacity once per round",
    "Resolve": "Take 5% less damage",
    "Reach": "Collect loot from 0.5 tiles farther away",
}


def begin(b, number):
    b.reward_round = number
    b.ready = False
    b.choice = b.axis = 0
    b.offers = []
    b.stage = "Blessing" if number <= 4 else "Shop" if b.job else "Class"
    roll(b)


def roll(b, slot=None):
    if b.stage == "Blessing":
        pool = [k for k in BLESSINGS if k not in b.blessings]
        b.offers = [(k, BLESSINGS[k], 1, {}) for k in random.sample(pool, 3)]
        b.message = "Choose one blessing for this run"
    elif b.stage == "Class":
        b.offers = [(k, d, 1, {}) for k, d in CLASSES.items()]
        b.message = "Choose your class / passive and active skill"
    elif b.stage == "Shop":
        core = [o for o in CORE if not b.ranks[o[0]]]
        pool = [
            o for o in LOOT + EXTRA[b.job] if b.ranks[o[0]] < o[2] and eligible(b, o[0])
        ]
        # Keep the other loot slots on purchase. Prefer unseen offers on reroll.
        keep = [
            o
            for i, o in enumerate(b.offers)
            if slot is not None and i != slot and o in pool
        ]
        fresh = [o for o in pool if o not in b.offers]
        fallback = [o for o in pool if o in b.offers and o not in keep]
        random.shuffle(fresh)
        random.shuffle(fallback)
        if slot is None:
            # Give both collections space whenever possible.
            classes = [o for o in fresh if o in EXTRA[b.job]]
            general = [o for o in fresh if o in LOOT]
            fresh = (
                classes[:1]
                + general[:1]
                + [o for o in fresh if o not in classes[:1] + general[:1]]
            )
        if slot is None:
            keep = (fresh + fallback)[:3]
        elif len(keep) < 3 and (fresh or fallback):
            keep.insert(slot - len(core), (fresh or fallback)[0])
        b.offers = core + keep
        b.message = "Core once each   /   3 rotating loot offers paid from your bag"
    b.choice = min(b.choice, len(b.offers))


def buy(b, i):
    if b.ready or not 0 <= i < len(b.offers):
        return False
    name, _, cap, cost = b.offers[i]
    if (
        not eligible(b, name)
        or b.ranks[name] >= cap
        or any(b.bag[k] < v for k, v in cost.items())
    ):
        b.message = "Not enough resources"
        b.g.sound(180)
        return False
    b.g.sound("forge")
    if b.stage == "Shop":
        if b.offers[i] not in CORE + LOOT + EXTRA[b.job]:
            return False
        b.bag.subtract(cost)
        b.ranks[name] += 1
        if "Point" in cost:
            b.offers.pop(i)
        else:
            roll(b, i)
        b.message = name + " upgraded"
        return True

    b.choice = 0
    b.offers = []
    if b.stage == "Blessing":
        b.blessings.add(name)
        b.stage = "Class" if b.reward_round == 2 else "Confirm"
    elif b.stage == "Class":
        b.job = name
        b.stage = "Confirm" if b.reward_round == 2 else "Shop"
    b.message = name + " unlocked"
    roll(b)
    return True


def bonus(r, b):
    return len(str(r.threat)) if b.holy else 0


@dataclass(eq=False)
class Device:
    owner: object
    pos: complex
    mine: bool
    cooldown: float = 0
    aim: complex = -1j
    flash: float = 0


def bomb_hit(r, b, e, origin):
    k = b.ranks
    damage = (
        1
        + bonus(r, b)
        + k["Overcharge"]
        + k["Catalyst"] * (e.slow > 0)
        + k["Echo"] * 0.5
    )
    if not tactics.hit(e, damage, origin):
        return False
    slow = max(int(b.job == "Alchemist"), 2 * k["Frostbite"], k["Glue"] * 1.5)
    if slow:
        e.slow = max(e.slow, slow + k["Permafrost"] + k["Afterglow"] * 0.5)
    if k["Shock"]:
        near = [
            f
            for f in r.foes
            if f is not e and abs(f.pos - e.pos) < 3 and r.line(e.pos, f.pos)
        ]
        for f in sorted(near, key=lambda f: abs(f.pos - e.pos))[: 1 + k["Arc flash"]]:
            tactics.hit(f, 1 + bonus(r, b), e.pos)
            r.beams.append((e.pos, f.pos, 0.22))
    if k["Pulse"] and not e.big and e.kind != "Mimic":
        e.stun = max(e.stun, 0.35)
    return True


def action(r, p, dt, down):
    b = p.build
    k = b.ranks
    p.cool = max(
        0, p.cool - dt * (1 + 0.1 * ("Haste" in b.blessings) + 0.12 * k["Tempo"])
    )
    if not down or p.cool or not p.alive or not b.job:
        p.charge = 0
        return
    if b.job == "Engineer":
        p.charge += dt
        if p.charge < 0.65:
            return
        p.charge = 0
        for mine in range(1 + k["Minefield"]):
            own = [d for d in r.devices if d.owner is p and d.mine == mine]
            if len(own) >= (3 if mine else 1 + k["Twin rigs"]):
                r.devices.remove(own[0])
            r.devices.append(Device(p, p.pos, bool(mine)))
        p.cool = 7 / (1 + k["Clockwork"])
        r.g.sound("forge")
        return
    near = sorted(
        [e for e in r.foes if abs(e.pos - p.pos) < 7 and r.line(p.pos, e.pos)],
        key=lambda e: abs(e.pos - p.pos),
    )
    if b.job == "Knight":
        p.cool = 1.2 - 0.3 * k["Footwork"]
        p.aim = tactics.unit(near[0].pos - p.pos if near else p.facing)
        p.slash = 0.22
        p.guard = max(p.guard, 0.3 * k["Parry"])
        r.g.walk(p, p.aim * (0.55 + 0.6 * k["Lunge"]))
        for e in near:
            if (
                abs(e.pos - p.pos) < (2.6 if b.holy else 2)
                and ((e.pos - p.pos) * p.aim.conjugate()).real >= -0.4
            ):
                tactics.hit(e, 2 + k["Tempered edge"] + bonus(r, b), p.pos)
                if not k["Cleave"]:
                    break
        r.g.sound("slash")
        return
    if b.job == "Warden":
        p.cool = 9
        radius = 3 + k["Sanctuary"] * 2
        for q in r.alive():
            if abs(q.pos - p.pos) <= radius:
                q.guard = max(q.guard, 2 + k["Bastion"] + b.holy)
                q.hp = min(q.build.maxhp, q.hp + 0.5 * (k["Mending"] + b.holy))
        damage = k["Rebuke"]
    elif b.job == "Scout":
        p.cool = 8 - 2 * k["Quickstep"]
        p.sprint = 3 + b.holy
        if b.holy:
            p.guard = max(p.guard, 1)
        v = r.map.vault
        if v.state == "hidden":
            v.revealed = True
            r.hint, r.hint_time = f"{v.kind} / left wall, first room", 3
        radius, damage = 3, 0
    elif b.job == "Alchemist":
        p.cool = 6
        radius, damage = 3 + k["Frost ring"] + b.holy, 1
    else:
        p.cool = 5 if b.holy else 6
        radius, damage = (2.5 + k["Wide burst"]) * (1.4 if b.holy else 1), 2
    damage += bonus(r, b)
    for e in near:
        if abs(e.pos - p.pos) <= radius:
            if damage:
                tactics.hit(e, damage, p.pos)
            if b.job == "Alchemist":
                e.slow = max(e.slow, 3 + 2 * (k["Deep freeze"] + b.holy))
            if k["Tripwire"]:
                e.slow = max(e.slow, 2)
    r.fields.append(tactics.Field("Skill", p.pos, radius, 0, 0.32, p))
    r.g.sound(850)


@dataclass
class ScoutThrow:
    pos: complex
    direction: complex
    javelin: bool
    damage: int
    remaining: float = 6

    def advance(self, r, dt):
        # Sample the path so fast throws cannot skip cover or small foes.
        distance = min(self.remaining, 18 * dt)
        steps = max(1, math.ceil(distance / 0.1))
        for _ in range(steps):
            previous = self.pos
            self.pos += self.direction * (distance / steps)
            if not r.clear(tactics.cell(self.pos)):
                return False
            for foe in r.foes:
                if foe.hp > 0 and abs(foe.pos - self.pos) <= foe.radius + 0.1:
                    tactics.hit(foe, self.damage, previous)
                    return False
        self.remaining -= distance
        return self.remaining > 0


def on_dash(r, p):
    b = p.build
    if b.job == "Scout":
        damage = (2 if b.holy else 1) + bonus(r, b)
        r.throws.append(ScoutThrow(p.pos, p.dash_direction, b.holy, damage))


def devices(r, dt):
    r.throws = [shot for shot in r.throws if shot.advance(r, dt)]
    r.beams = [(a, b, t - dt) for a, b, t in r.beams if t > dt]
    # Fire shots travel to their target and stop if cover closes in between.
    active = []
    for pos, target, device in r.firebolts:
        if target.hp <= 0 or not r.line(pos, target.pos):
            continue
        delta = target.pos - pos
        if abs(delta) <= dt * 13 + target.radius:
            turret_hit(r, device, target, 2)
        else:
            active.append((pos + tactics.unit(delta) * dt * 13, target, device))
    r.firebolts = active
    for device in r.devices[:]:
        b, z = device.owner.build, device.pos
        device.cooldown -= dt
        device.flash = max(0, device.flash - dt)
        reach = 1.1 if device.mine else 5.5 + 2 * b.ranks["Long barrel"]
        target = min(
            (
                e
                for e in r.foes
                if e.hp > 0 and abs(e.pos - z) < reach and r.line(z, e.pos)
            ),
            key=lambda e: abs(e.pos - z),
            default=None,
        )
        if target is None:
            continue
        if not device.flash:
            device.aim = tactics.unit(target.pos - z)
        if device.cooldown > 0:
            continue
        if device.mine:
            for e in r.foes:
                if abs(e.pos - z) < 2.3:
                    tactics.hit(e, 3 + bonus(r, b), z)
            r.devices.remove(device)
            r.g.sound(110)
            for d in (1, -1):
                r.effects.append((z, d, 0.35))
        else:
            device.flash = 0.14
            device.cooldown = 0.8 if b.holy else 1.25
            if b.holy:
                r.firebolts.append((z, target, device))
            else:
                turret_hit(r, device, target, 1)
                r.beams.append((z, target.pos, 0.14))
            r.g.sound(370)


def turret_hit(r, device, target, base):
    b = device.owner.build
    if tactics.hit(target, base + bonus(r, b), device.pos) and b.ranks["Cold coil"]:
        target.slow = max(target.slow, 2)


def paint(r, s, xy):
    for shot in r.throws:
        z, d = shot.pos, shot.direction
        if shot.javelin:
            pg.draw.line(s, "#ffdb55", xy(z - 0.55 * d), xy(z), 4)
            pg.draw.polygon(
                s,
                "#ffe8a6",
                [
                    xy(z + 0.12 * d),
                    xy(z - (0.13 + 0.09j) * d),
                    xy(z - (0.13 - 0.09j) * d),
                ],
            )
        else:
            pg.draw.circle(s, "#292630", xy(z), 8)
            pg.draw.circle(s, "#bbb2a5", xy(z), 6)
            pg.draw.circle(s, "#fff3d4", xy(z - 0.035 - 0.04j), 2)
    for device in r.devices:
        z = device.pos
        x, y = xy(z)
        pg.draw.circle(s, "#171922", (x, y), 19)
        pg.draw.circle(s, "#ba8856", (x, y), 15)
        if device.mine:
            pg.draw.circle(s, "#ff6553", (x, y), 6)
            continue
        color = "#ffe56b" if device.owner.build.holy else "#76ffe5"
        muzzle = xy(z + device.aim * (0.56 - device.flash))
        pg.draw.line(s, "#18202e", (x, y), muzzle, 15)
        pg.draw.line(s, "#8397a7", (x, y), muzzle, 9)
        pg.draw.circle(s, "#334454", (x, y), 13)
        pg.draw.circle(s, color, (x, y), 7)
        if device.flash:
            pg.draw.circle(s, color, muzzle, round(85 * device.flash))
            pg.draw.circle(s, "#fffad2", muzzle, 5)
    for pos, target, _ in r.firebolts:
        d = tactics.unit(target.pos - pos)
        for i, col in enumerate(("#fff5a8", "#ffdc54", "#d49722")):
            pg.draw.circle(s, col, xy(pos - i * 0.14 * d), 9 - i * 2)
    for a, b, t in r.beams:
        pg.draw.line(s, "#a4fff9", xy(a), xy(b), 5)
    for p in r.alive():
        if p.slash:
            cleave = bool(p.build.ranks["Cleave"])
            angle = (0.11 - p.slash) * 12 if cleave else 0
            d = p.aim * complex(math.cos(angle), math.sin(angle))
            h = p.pos + d * 0.46
            reach = 2.6 if p.build.holy else 2
            tip = p.pos + d * reach
            if p.build.holy:
                for i in range(10):
                    point = h + (tip - h) * i / 10
                    flame = point - d * 0.18 + d * 0.18j * math.sin(40 * r.elapsed + i)
                    pg.draw.line(s, "#ffc436", xy(point), xy(flame), 14)
                    pg.draw.circle(s, "#ffe78a", xy(point), 10)
            pg.draw.polygon(
                s,
                "#fff3a4" if p.build.holy else "#d4f4ff",
                [xy(h + 0.11j * d), xy(tip), xy(h - 0.11j * d)],
            )
            pg.draw.line(s, "#e8ad51", xy(h + 0.19j * d), xy(h - 0.19j * d), 6)
            if cleave:
                points = [
                    xy(
                        p.pos
                        + reach * d * complex(math.cos(i * 0.05), math.sin(i * 0.05))
                    )
                    for i in range(-15, 1)
                ]
                pg.draw.lines(
                    s, "#ffda55" if p.build.holy else "#97dbdf", False, points, 4
                )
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


def sheet_seat(g, pos):
    for seat, (_, rect) in zip(g.seats, panels(g)):
        if rect.collidepoint(pos) and 0 <= pos[1] - rect.centery + 175 < 32:
            return seat


def shop_command(g, b, key):
    if b.ready:
        if key in ("done", "buy"):
            b.ready = False
        return
    can_ready = b.stage in ("Shop", "Confirm")
    if key in ("up", "down"):
        b.choice = (b.choice + (1 if key == "down" else -1)) % (
            len(b.offers) + can_ready
        )
    elif key == "reroll" and b.stage == "Shop":
        roll(b)
    elif can_ready and (key == "done" or (key == "buy" and b.choice == len(b.offers))):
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
                if abs(e.pos[0] - rect.centerx) > min(rect.w - 34, 830) // 2 - 12:
                    return
                index, offset = divmod(y - 80, 33)
                if 0 <= index < len(rows(b)) and offset < 30:
                    b.choice = index
                    shop_command(g, b, "buy")
                elif 314 <= y < 349:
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


def rows(b):
    if b.stage in ("Shop", "Confirm"):
        return b.offers + [("Ready", "Continue when everyone is ready", 1, {})]
    return b.offers


def workshop(g, text, box):
    from pygame import Color

    for i, (b, rect) in enumerate(panels(g)):
        tint = Color(("#66cbd4", "#ef8266", "#f8cf61", "#bca0ef")[i])
        x, y = rect.center
        y -= 175
        w = min(rect.w - 34, 830)
        box("#242120", x - w // 2, y, w, 349, 12)
        text(
            f"P{i + 1}   /   {g.seats[i]}    •    {b.job or 'The Forge'}    •    Lv {b.level}   My Character [Tab / X]",
            x,
            y + 17,
            24,
            tint,
        )
        text(
            "    ".join(
                f"{key} {b.bag[key]:g}"
                for key in ["Point", "Coin", "Bone", "Blood", "Artifact"]
            ),
            x,
            y + 40,
            21,
        )
        if b.ready:
            text("READY", x, y + 145, 43, tint)
            text("Waiting for the others. Confirm to return.", x, y + 195, 22)
            continue
        text(b.message, x, y + 63, 21, tint)
        for j, (name, desc, cap, cost) in enumerate(rows(b)):
            active = j == b.choice
            yy = y + 80 + 33 * j
            col = "#211c16" if active else "#ffedcf"
            box(tint if active else "#4c4035", x - w // 2 + 12, yy, w - 24, 30, 7)
            price = " + ".join(f"{v} {k}" for k, v in cost.items())
            if cost:
                section = (
                    "CORE"
                    if "Point" in cost
                    else "CLASS" if (name, desc, cap, cost) in EXTRA[b.job] else "LOOT"
                )
                if name in REQUIRES:
                    desc += f" (needs {REQUIRES[name]})"
                name += f" {b.ranks[name]}/{cap}"
                name = f"{section}  {name}   {price}"
            line = f"{name}  /  {desc}"
            size = 20
            while pg.font.Font(None, size).size(line)[0] > w - 35:
                size -= 1
            text(line, x, yy + 15, size, col)
        if b.stage in ("Blessing", "Confirm") and b.blessings:
            text("Your blessings", x, y + 230, 22, tint)
            text("   /   ".join(sorted(b.blessings)), x, y + 257, 21)
        controls = {
            "WASD": ("W/S   Space", "R"),
            "Arrows": ("Arrows   Right Shift", "/"),
        }
        select, reroll = controls.get(g.seats[i], ("Stick   A", "Y"))
        hint = select + (" buy" if b.stage == "Shop" else " select")
        if b.stage == "Shop":
            hint += f"    {reroll} reroll loot free"
        text(hint, x, y + 330, 21)


def guide_pages():
    def entries(pool):
        return [
            (
                name,
                desc + (" / needs " + REQUIRES[name] if name in REQUIRES else ""),
                " + ".join(f"{n} {k}" for k, n in cost.items()),
                str(cap),
            )
            for name, desc, cap, cost in pool
        ]

    pages = {"Core": entries(CORE)}
    for i in range(0, len(LOOT), 6):
        pages[f"Loot {1+i//6}"] = entries(LOOT[i : i + 6])
    pages["Classes"] = [(name, desc, "Free", "1") for name, desc in CLASSES.items()]
    for job, pool in EXTRA.items():
        pages[job] = entries([o for o in pool if o not in SCOUT_DASH]) + [
            ("Holy", HOLY_TRAITS[job], "Sacred Crucifix", "1")
        ]
    pages["Scout dash"] = entries(SCOUT_DASH)
    pages["Rarity"] = [
        (
            name,
            f"Speed {r.speed:g}x   HP {r.health:g}x   Damage {r.damage:g}x",
            f"{r.cost}x",
            f"{r.loot}x",
        )
        for name, r in enc.RARITIES.items()
    ]
    pages["Auras"] = [
        (name, m.effect, f"{m.cost}x", f"{m.loot}x")
        for name, m in enc.MODIFIERS.items()
    ]
    notes = {
        "Slime": "Avoid its hops",
        "Demon": "Keep out of bite range",
        "Skeleton": "Break line of sight to dodge bones",
        "Big Demon": "Sidestep the axe lane",
    }
    notes.update({k: v[3] for k, v in enc.CREATURES.items()})
    enemies = [
        (
            kind,
            notes[kind],
            " / ".join(str(enc.first_round(kind, level)) for level in range(3)),
            str(cost),
        )
        for kind, cost in sorted(enc.BASE.items(), key=lambda item: item[1])
    ]
    pages["Foes 1"], pages["Foes 2"] = enemies[:7], enemies[7:]
    pages["Bosses"] = [(k, v[3], str(v[1]), str(v[0])) for k, v in enc.BOSSES.items()]
    pages["Bosses"].append(
        (
            "Thamiel",
            "Enter ring to wake. Colored demons call 4 bats per slam.",
            "Optional",
            "Hall",
        )
    )
    pages["Classic"] = [
        ("+   Capacity", "Place one more bomb at a time", "Crate", "-"),
        ("R   Range", "Extend blast reach by one tile", "Crate", "-"),
        (">>   Speed", "Move faster until the speed limit", "Crate", "-"),
    ]
    return pages
