"""Personal progression and active skills for Rogue."""

from dataclasses import dataclass, field
from functools import lru_cache
import math
import random
import pygame as pg

import tactics
import alchemy
import encounters as enc

CLASSES = {
    "Demolitionist": "Blast guard / +0.5 reach / burst for 2 (6s)",
    "Engineer": "Hold to build (3.5s) / tap to power nearby turrets for 10s (7s)",
    "Knight": "+10% speed / dash and slash for 2 (1.2s)",
    "Alchemist": "Flask 3 DPS, 30% slow / heal for 50% DPS for 4s (10s)",
    "Warden": "+1 HP / heal 15% max HP and shield party 3s (9s)",
    "Scout": "3 dashes / throw stones and sprint to reveal secrets (8s)",
}

HOLY_TRAITS = {
    "Demolitionist": "2x bombs, +20% fuse (+30% Void), burst detonates bombs",
    "Engineer": "102 base fire damage every 0.8s. Overcharge 20s / Void 30s",
    "Knight": "Radiant sword reaches 30% farther",
    "Alchemist": "75% radius, 50% slow, full healing. Void adds 50% passive healing",
    "Warden": "Shield lasts 4s and heals another 0.5 HP",
    "Scout": "Javelin on dash / sprint 4s with 1s protection",
}

TRAITS = {
    "Demolitionist": [
        ("Pierce", "Blast through one crate"),
        ("Starburst", "Add diagonal blast arms"),
        ("Overcharge", "+1 bomb damage"),
        ("Excavator", "10% bone from blasted crates"),
        ("Wide burst", "+1 burst radius"),
        ("Aftershock", "Rare / Double Burst damage"),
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
        ("Cleave", "Sweep all in front, full circle with Mastery"),
        ("Parry", "Invulnerable for 0.3s on slash"),
        ("Enrage", "Per kill: +10% size, +15% damage, 5 stacks, 3s"),
        ("Close guard", "Take 30% less damage from foes within 2 tiles"),
        ("Hold fast", "Slash hit near 2+ foes within 2 tiles heals 0.5 HP"),
        ("Footwork", "Slash cooldown falls to 0.9s"),
    ],
    "Warden": [
        ("Sanctuary", "+2 shield radius"),
        ("Mending", "Shield heals an extra 0.5 HP"),
        ("Bastion", "+1s shield duration"),
        ("Battle tempo", "3s in shield: 2x attack and skill recovery"),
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
EXTRA["Alchemist"] = alchemy.GEAR
EXTRA["Engineer"].extend([
    ("Relay", "Power turrets within 5 tiles", 1, {"Coin": 5}),
    ("Double barrel", "Hold skill by turret to double fire rate", 1, {"Coin": 5}),
])
EXTRA["Warden"].append(
    ("Fighting Spirit", "Nearest ally: 2x damage, +35% speed, 75% resistance", 1,
     {"Artifact": 1, "Crucifix": 1})
)
SCOUT_DASH = [
    ("Scatter", "3 / 5 / 7 shots in a 35 / 48 / 60 degree fan", 3, {"Coin": 6}),
    ("Ricochet", "Bounce once off cover", 1, {"Bone": 2}),
    ("Skewer", "Pass through enemies", 1, {"Blood": 2}),
    ("Long throw", "+100% projectile range", 1, {"Coin": 9}),
    ("Heavy throw", "+100% projectile damage", 1, {"Blood": 3}),
    ("Dash cooldown", "Recharge in 2s, then 1s (base 3s)", 2, {"Coin": 4}),
    ("Dash charge", "Store 4 charges, then 5", 2, {"Coin": 4}),
    ("Dash distance", "Dash 25% farther, then 40% total", 2, {"Coin": 4}),
]
EXTRA["Scout"].extend(SCOUT_DASH)
REQUIRES = {
    "Cold coil": "Frostbite",
    "Permafrost": "Frostbite",
    "Arc flash": "Shock",
    "Echo": "Afterglow",
}


PICKUP_UPGRADES = {"Compass", "Loot Magnet", "Far sight"}


def eligible(b, name):
    if name in PICKUP_UPGRADES and len(getattr(b.g, "players", ())) >= 2:
        return False
    return name not in REQUIRES or b.ranks[REQUIRES[name]] > 0


def control(seat):
    return {"WASD": "E", "Arrows": "R Ctrl"}.get(seat, "X")


CHEST_UPGRADES = [
    ("Blast size", "+25% of base reach", 5, {"Point": 1}),
    ("Capacity", "+1 active bomb", 5, {"Point": 1}),
    ("Speed", "+10% movement speed per rank", 5, {"Point": 1}),
]
CORE = CHEST_UPGRADES + [
    ("Vitality", "+1 maximum HP", 1, {"Point": 1}),
    ("Resilience", "+0.3s immunity after damage", 1, {"Point": 1}),
    ("Shop refill", "Sold out? 2 free common items once per visit", 1, {"Point": 1}),
]
LOOT = [
    ("Blast guard", "Ignore player bomb damage", 1, {"Coin": 8, "Artifact": 1}),
    ("Heart iron", "+1 maximum health", 3, {"Blood": 2}),
    ("Quick fuse", "Bombs burst 0.25 seconds earlier", 3, {"Coin": 4}),
    ("Loot Magnet", "Draw loot from two more tiles away", 2, {"Coin": 3}),
    ("Second wind", "Survive one lethal hit per round with 1 HP", 1, {"Blood": 2}),
    ("Scavenger", "+5% chest bone chance", 8, {"Bone": 1, "Coin": 3}),
    ("Scholar", "Earn 25% more XP", 1, {"Coin": 6}),
    ("Afterglow", "Fire +0.15s and bomb slows +0.5s", 2, {"Coin": 4}),
    ("Bone ward", "Block the first bone each round", 1, {"Bone": 1}),
    ("Siphon", "Heal 1 HP every third enemy defeat", 1, {"Blood": 3, "Artifact": 1}),
    ("Grace", "Gain 0.5 seconds of extra hit immunity", 2, {"Coin": 4}),
    ("Shatter", "Destroy bones caught in blasts", 1, {"Coin": 4}),
    ("Frostbite", "Slow enemy movement by 45% for 2 seconds", 1, {"Coin": 5}),
    ("Regrowth", "Heal 0.5% of max HP per second", 1, {"Coin": 5}),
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
LOOT += [
    ("Bloodhound", "+2% chest blood chance", 8, {"Coin": 4}),
    ("Relic sense", "+1% chest artifact chance", 8, {"Blood": 1}),
    ("Threat scavenging", "+1 loot budget per threat digit", 5, {"Bone": 1}),
    ("Restock", "Gain one full shop refresh", 1, {"Artifact": 1, "Blood": 2}),
]
RARE = {"Aftershock", "Fighting Spirit", "Blast guard", "Siphon", "Restock"}
# Complete base prices once so the shop, simulator and guide share the same costs.
for _name, _, _, _cost in CORE + LOOT + sum(EXTRA.values(), []):
    _cost.setdefault("Coin", 3 if "Point" in _cost else 5)
    if "Blood" not in _cost and "Bone" not in _cost:
        _cost["Blood" if _name in {"Vitality", "Rations", "Bloodhound", "Fighting Spirit"} else "Bone"] = 1
    if _name in RARE:
        _cost["Artifact"] = 1

BASE = CORE + LOOT
BLESSING_LIMITS = {"Resolve": 1, "Mastery": 2}

BLESSINGS = {
    "Might": "+1 damage",
    "Fleet": "+25% movement speed",
    "Prosperity": "+25% loot from all sources",
    "Resolve": "Take 20% less damage (once only)",
    "Vigor": "+3 current and maximum HP",
    "Haste": "+30% attack, skill and dash recharge speed",
    "Mastery": "Upgrade your class when chosen",
}

MASTERY = {
    "Engineer": "+1 active turret slot",
    "Scout": "+1 follow-up volley per dash, 0.15s apart",
    "Knight": "Gain Cleave / second swing from the other side",
    "Warden": "Heal 20% / 25% max HP, +25% radius per stack",
    "Alchemist": "Pools last 1 second longer",
    "Demolitionist": "+1 burst radius",
}


def blessing_text(b, name):
    if name == "Mastery" and b.job:
        return MASTERY[b.job]
    return BLESSINGS[name]



LAST_BLESSING = 10


def begin(b, number, *, merchant=False):
    b.merchant = merchant
    b.refill_used = False
    b.bought_core = set()
    b.reward_round = number
    b.ready = False
    b.choice = b.axis = 0
    b.offers = []
    if merchant:
        b.stage = "Shop"
    elif number <= LAST_BLESSING:
        b.stage = "Blessing"
    else:
        b.stage = "Shop" if b.job else "Class"
    roll(b)


def blessing_available(b, name):
    return name not in BLESSING_LIMITS or b.blessings.count(name) < BLESSING_LIMITS[name]


def roll(b):
    if b.stage == "Blessing":
        pool = [k for k in BLESSINGS if blessing_available(b, k)]
        b.offers = [(k, blessing_text(b, k), 1, {}) for k in random.sample(pool, 3)]
        b.message = "Stack limits / Resolve 1 / Mastery 2"
    elif b.stage == "Class":
        b.offers = [(k, d, 1, {}) for k, d in CLASSES.items()]
        b.message = "Choose your class / passive and active skill"
    elif b.stage == "Shop":
        b.free_items = set()
        core = [o for o in CORE if b.ranks[o[0]] < o[2] and o[0] not in b.bought_core]
        pool = available_stock(b)
        common = [o for o in pool if o[0] not in RARE]
        rare = [o for o in pool if o[0] in RARE]
        random.shuffle(common)
        special = next((o for o in common if o in EXTRA.get(b.job, [])), None)
        if special:
            common.remove(special)
            common.insert(0, special)
        random.shuffle(rare)
        if rare and random.random() < 0.15:
            common.insert(1, rare.pop())
        common.extend(rare)
        b.offers = core
        add_stock(b, common[:len(CORE) + 3 - len(core)], pool)
        b.message = "Ready to resume this round" if b.merchant else "Limited stock  /  New offers next round"
    b.choice = min(b.choice, len(b.offers))


def available_stock(b):
    return [o for o in LOOT + EXTRA.get(b.job, [])
            if b.ranks[o[0]] < o[2] and eligible(b, o[0])]


def add_stock(b, stock, pool):
    b.offers.extend(stock)
    # Keep visual previews independent of gameplay randomness.
    b.preview = random.Random().sample(pool, min(12, len(pool)))
    b.reveal_start = pg.time.get_ticks()
    b.reveal_order = {item[0]: i for i, item in enumerate(stock)}


def preview_item(b, name):
    index = b.reveal_order.get(name)
    if index is None:
        return None
    frame = (pg.time.get_ticks() - b.reveal_start) // 65
    if frame < 8 + 2 * index:
        return b.preview[(frame + 3 * index) % len(b.preview)]


def price(b, name, cost):
    if name in getattr(b, "free_items", ()):
        return {}
    if "Point" in cost:
        return {**cost, "Point": cost["Point"] + sum(b.ranks.values())}
    return {k: math.ceil(v * 1.25 ** b.ranks[name]) for k, v in cost.items()}


def buy(b, i):
    if b.ready or not 0 <= i < len(b.offers):
        return False
    name, _, cap, cost = b.offers[i]
    if b.stage == "Blessing" and not blessing_available(b, name):
        return False
    cost = price(b, name, cost)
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
        if b.offers[i] not in CORE + LOOT + EXTRA.get(b.job, []):
            return False
        b.bag.subtract(cost)
        b.ranks[name] += 1
        if "Point" in cost:
            b.bought_core.add(name)
        b.offers.pop(i)
        b.free_items.discard(name)
        if (b.ranks["Shop refill"] and not b.refill_used
                and all("Point" in o[3] for o in b.offers)):
            pool = [o for o in available_stock(b) if o[0] not in RARE]
            stock = random.sample(pool, min(2, len(pool)))
            b.refill_used = True
            b.free_items.update(item[0] for item in stock)
            add_stock(b, stock, pool)
        if b.merchant:
            player = next(p for p in b.g.players if p.build is b)
            b.apply(player)
            if name == "Bone ward":
                player.ward = True
            if name == "Second wind":
                player.revive = True
        if name == "Restock":
            b.refresh = True
        b.message = name + " upgraded"
        return True

    b.choice = 0
    b.offers = []
    if b.stage == "Blessing":
        if name == "Vigor":
            b.pending_hp += 3
        b.blessings.append(name)
        if b.reward_round % 5 == 0:
            b.stage = "Shop" if b.job else "Class"
        else:
            b.stage = "Class" if b.reward_round == 2 else "Confirm"
    elif b.stage == "Class":
        b.job = name
        if name == "Demolitionist":
            b.ranks["Blast guard"] = 1
        b.stage = "Confirm" if b.reward_round == 2 or getattr(b.g.run, "choosing_classes", False) else "Shop"
    grant_mastery(b)
    b.message = name + " unlocked"
    roll(b)
    return True


def grant_mastery(b):
    if b.job == "Knight" and b.mastery:
        b.ranks["Cleave"] = 1


def attack_bonus(r, b):
    return bonus(r, b) + b.blessings.count("Might")


def bonus(r, b):
    return len(str(r.threat)) * (1 + b.void) if b.holy else 0


@dataclass(eq=False)
class Device:
    owner: object
    pos: complex
    mine: bool
    cooldown: float = 0
    aim: complex = -1j
    flash: float = 0
    twin: bool = False
    overcharge: float = 0
    side: int = 1


ENRAGE_TIME = 3


def player_hit(b, e, damage, origin):
    if e.hp <= 0 or not tactics.hit(e, damage, origin):
        return False
    if e.hp <= 0 and b.job == "Knight" and b.ranks["Enrage"]:
        b.combo = min(5, b.combo + 1)
        b.combo_time = ENRAGE_TIME
    return True


def hit_damage(r, b, base):
    return (base + attack_bonus(r, b)) * b.damage_scale


def bomb_damage(r, b, slowed=False):
    k = b.ranks
    return hit_damage(r, b, 1 + k["Overcharge"] + k["Catalyst"] * slowed + k["Echo"] * .5)


def dash_damage(r, b):
    if b.job != "Scout":
        return 0
    return hit_damage(r, b, 1) * (1 + b.ranks["Heavy throw"] + .5 * b.holy)


def skill_damage(r, b):
    if b.job == "Knight":
        return hit_damage(r, b, 2 + b.ranks["Tempered edge"]) * (1 + .15 * b.combo)
    if b.job == "Engineer":
        return hit_damage(r, b, 1 + b.holy) + 100
    if not b.job:
        return 1
    if b.job == "Demolitionist":
        return hit_damage(r, b, 2) * (1 + b.ranks["Aftershock"])
    if b.job == "Warden":
        return 0
    return 0 if b.job == "Alchemist" else hit_damage(r, b, 0)


def bomb_hit(r, b, e, origin):
    k = b.ranks
    if not player_hit(b, e, bomb_damage(r, b, e.slow > 0), origin):
        return False
    slow = max(2 * k["Frostbite"], k["Glue"] * 1.5)
    if slow and not alchemy.immune(e):
        e.slow = max(e.slow, slow + k["Permafrost"] + k["Afterglow"] * 0.5)
    if k["Shock"]:
        near = [
            f
            for f in r.foes
            if f is not e and abs(f.pos - e.pos) < 3 and r.line(e.pos, f.pos)
        ]
        for f in sorted(near, key=lambda f: abs(f.pos - e.pos))[: 1 + k["Arc flash"]]:
            player_hit(b, f, hit_damage(r, b, 1), e.pos)
            r.beams.append((e.pos, f.pos, 0.22))
    if k["Pulse"] and not e.big and e.kind != "Mimic":
        e.stun = max(e.stun, 0.35)
    return True


SWING_TIME = 0.22


def nearby_targets(r, p):
    distance = 8 if p.build.job == "Knight" else 7
    return sorted(
        (e for e in r.foes if e.hp > 0 and abs(e.pos - p.pos) < distance
         and r.line(p.pos, e.pos)),
        key=lambda e: abs(e.pos - p.pos),
    )


def knight_hit(r, p, near):
    b = p.build
    k = b.ranks
    # Snapshot each swing so all its targets take the same base damage.
    p.sword_scale = b.sword_scale
    reach = (2.6 if b.holy else 2) * p.sword_scale
    damage = skill_damage(r, b)
    surrounded = k["Hold fast"] and sum(abs(e.pos - p.pos) <= 2 for e in near) >= 2
    landed = False
    for e in near:
        offset = e.pos - p.pos
        if abs(offset) >= reach:
            continue
        if not (b.mastery and k["Cleave"]) and (offset * p.aim.conjugate()).real < -0.4:
            continue
        if player_hit(b, e, damage, p.pos):
            landed = True
        if not (b.mastery or k["Cleave"]):
            break
    if landed and surrounded:
        p.hp = min(b.maxhp, p.hp + 0.5)
    r.g.sound("slash")


def action(r, p, dt, down):
    b = p.build
    k = b.ranks
    p.slash -= dt
    if p.return_swing and p.slash <= 1e-9 and p.alive:
        p.return_swing = False
        p.swing_direction = -1
        p.slash += SWING_TIME
        knight_hit(r, p, nearby_targets(r, p))
    p.slash = max(0, p.slash)
    b.combo_time = max(0, b.combo_time - dt)
    if not b.combo_time:
        b.combo = 0
    recovery = 1.25 if "Accelerant" in p.pool_buffs else 1
    p.cool = max(
        0, p.cool - dt * recovery * (2 if b.tempo > 0 else 1) * (1 + b.attack_bonus + 0.12 * k["Tempo"])
    )
    if b.job == "Engineer" and not down and p.charge and p.alive and not p.stunned:
        nearby = [d for d in r.devices if not d.mine and d.owner is p and in_range(d)]
        if nearby:
            for d in nearby:
                d.overcharge = 30 if b.void else 20 if b.holy else 10
            p.cool = 7
            r.g.sound("forge")
    if not down or p.cool or not p.alive or (p.slash and b.job == "Knight" and b.mastery == 2):
        p.charge = 0
        return
    if b.job == "Engineer":
        p.charge += dt
        if p.charge < 0.65:
            return
        p.charge = 0
        if k["Double barrel"]:
            nearby = [d for d in r.devices if d.owner is p and not d.mine
                      and not d.twin and abs(d.pos - p.pos) <= 1]
            if nearby:
                turret = min(nearby, key=lambda d: abs(d.pos - p.pos))
                turret.twin = True
                turret.cooldown *= .5
                p.cool = 7 / (1 + k["Clockwork"])
                r.g.sound("forge")
                return
        for mine in range(1 + k["Minefield"]):
            own = [d for d in r.devices if d.owner is p and d.mine == mine]
            if len(own) >= (3 if mine else 1 + k["Twin rigs"] + b.mastery):
                r.devices.remove(own[0])
            r.devices.append(Device(p, p.pos, bool(mine)))
        p.cool = 3.5 / (1 + k["Clockwork"])
        r.g.sound("forge")
        return
    near = nearby_targets(r, p)
    if not b.job:
        p.cool = 3
        p.slash = SWING_TIME
        p.aim = tactics.unit(p.facing)
        for e in near:
            if abs(e.pos - p.pos) <= 1:
                player_hit(b, e, skill_damage(r, b), p.pos)
        r.g.sound(850)
        return
    if b.job == "Knight":
        p.cool = 1.2 - 0.3 * k["Footwork"]
        p.aim = tactics.unit(near[0].pos - p.pos if near else p.facing)
        p.slash = SWING_TIME
        p.guard = max(p.guard, 0.3 * k["Parry"])
        r.g.walk(p, p.aim * (0.55 + 0.6 * k["Lunge"]))
        p.return_swing = b.mastery == 2
        p.swing_direction = 1
        knight_hit(r, p, near)
        return
    if b.job == "Warden":
        p.cool = 9
        radius = (3 + k["Sanctuary"] * 2) * (1 + 0.25 * b.mastery)
        heal_fraction = (15 + 5 * b.mastery) / 100
        flat_heal = 0.5 * (k["Mending"] + b.holy)
        for q in r.alive():
            if abs(q.pos - p.pos) <= radius:
                q.guard = max(q.guard, 3 + int(bool(k["Bastion"] or b.holy)))
                q.hp = min(q.build.maxhp, q.hp + q.build.maxhp * heal_fraction + flat_heal)
                if k["Battle tempo"]:
                    q.build.tempo = 3
    elif b.job == "Scout":
        p.cool = 8 - 2 * k["Quickstep"]
        p.sprint = 3 + b.holy
        if b.holy:
            p.guard = max(p.guard, 1)
        hidden = [v for v in r.map.vaults if v.state == "hidden"]
        if hidden:
            v = min(hidden, key=lambda secret: abs(secret.door-p.pos))
            v.revealed = True
            r.hint, r.hint_time = f"{v.kind} / left wall, room {v.room}", 3
        radius = 3
    elif b.job == "Alchemist":
        p.cool = 10 - 2 * k["Reflux"]
        alchemy.activate(r, b)
        r.g.sound(850)
        return
    else:
        p.cool = 5 if b.holy else 6
        radius = (2.5 + b.mastery + k["Wide burst"]) * (1.4 if b.holy else 1)
        if b.holy_demolitionist:
            r.g.detonate([z for z in r.g.bombs if abs(z - p.pos) <= radius])
    damage = skill_damage(r, b)
    for e in near:
        if abs(e.pos - p.pos) <= radius:
            if damage:
                tactics.hit(e, damage, p.pos)
            if k["Tripwire"] and not alchemy.immune(e):
                e.slow = max(e.slow, 2)
    if b.job != "Scout":
        r.fields.append(tactics.Field("Skill", p.pos, radius, 0, 0.32, p))
    r.g.sound(850)


@dataclass
class ScoutThrow:
    pos: complex
    direction: complex
    javelin: bool
    damage: int
    remaining: float = 6
    bounce: bool = False
    pierce: bool = False
    delay: float = 0
    struck: set = field(default_factory=set)

    def advance(self, r, dt):
        if self.delay:
            elapsed = min(dt, self.delay)
            self.delay -= elapsed
            dt -= elapsed
            if dt <= 0:
                return True
        # Sample the path so fast throws cannot skip cover or small foes.
        distance = min(self.remaining, 18 * dt)
        steps = max(1, math.ceil(distance / 0.1))
        for _ in range(steps):
            previous = self.pos
            self.pos += self.direction * (distance / steps)
            if not r.clear(tactics.cell(self.pos)):
                if not self.bounce:
                    return False
                self.bounce = False
                delta = self.pos - previous
                self.pos = previous
                x = r.clear(tactics.cell(previous + delta.real))
                y = r.clear(tactics.cell(previous + delta.imag * 1j))
                self.direction = self.direction.conjugate() * (1 if x else -1) if x != y else -self.direction
                continue
            for foe in r.foes:
                if id(foe) in self.struck:
                    continue
                if foe.hp > 0 and abs(foe.pos - self.pos) <= foe.radius + 0.1:
                    tactics.hit(foe, self.damage, previous)
                    self.struck.add(id(foe))
                    if not self.pierce:
                        return False
        self.remaining -= distance
        return self.remaining > 0


def on_dash(r, p):
    b = p.build
    if b.job == "Scout":
        rank = b.ranks["Scatter"]
        spread = math.radians((0, 35, 48, 60)[rank])
        damage = dash_damage(r, b)
        reach = 6 * (1 + b.ranks["Long throw"] + .35 * b.holy)
        for i in range(-rank, rank + 1):
            angle = spread * i / max(1, 2 * rank)
            direction = p.dash_direction * complex(math.cos(angle), math.sin(angle))
            for volley in range(1 + b.mastery):
                r.throws.append(ScoutThrow(
                    p.pos, direction, b.holy, damage, reach,
                    bool(b.ranks["Ricochet"]), bool(b.ranks["Skewer"]),
                    delay=0.15 * volley,
                ))


def powered(device):
    return device.overcharge > 0 or in_range(device)


def in_range(device):
    owner = device.owner
    return owner.alive and abs(owner.pos - device.pos) <= (5 if owner.build.ranks["Relay"] else 3)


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
        device.overcharge = max(0, device.overcharge - dt)
        b, z = device.owner.build, device.pos
        if not device.mine and not powered(device):
            device.flash = 0
            continue
        device.cooldown -= dt * (1 + b.attack_bonus) * (2 if b.tempo > 0 else 1)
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
                    tactics.hit(e, hit_damage(r, b, 3), z)
            r.devices.remove(device)
            r.g.sound(110)
            for d in (1, -1):
                r.effects.append((z, d, 0.35))
        else:
            device.flash = 0.14
            device.cooldown = 0.8 if b.holy else 1.25
            if device.twin:
                device.cooldown *= .5
                device.side *= -1
                z += device.aim * .38 + device.aim * .14j * device.side
            if b.holy:
                r.firebolts.append((z, target, device))
            else:
                turret_hit(r, device, target, 1)
                r.beams.append((z, target.pos, 0.14))
            r.g.sound(370)


def turret_hit(r, device, target, base):
    b = device.owner.build
    if (tactics.hit(target, hit_damage(r, b, base) + 100, device.pos)
            and b.ranks["Cold coil"] and not alchemy.immune(target)):
        target.slow = max(target.slow, 2)


def paint(r, s, xy):
    for shot in r.throws:
        if shot.delay:
            continue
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
        if device.overcharge:
            pg.draw.circle(s, "#ffbd46", (x, y), 24, 3)
        if not powered(device):
            color = "#57525c"
        for side in ((-1, 1) if device.twin else (0,)):
            start = z + device.aim * .14j * side
            tip = xy(start + device.aim * (.56 - device.flash))
            pg.draw.line(s, "#18202e", xy(start), tip, 15)
            pg.draw.line(s, "#8397a7", xy(start), tip, 9)
            if not side or side == device.side:
                muzzle = tip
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
        if p.build.combo:
            x, y = xy(p.pos)
            for i in range(5):
                color = "#ff712e" if i < p.build.combo else "#492b32"
                pg.draw.rect(s, color, (x - 17 + 7*i, y - 34, 6, 5))
            pg.draw.rect(s, "#ffd98c", (x - 17, y - 27, round(34 * p.build.combo_time / ENRAGE_TIME), 2))
        if p.slash and not p.build.job:
            angle = math.tau * (1 - p.slash / SWING_TIME)
            d = p.aim * complex(math.cos(angle), math.sin(angle))
            trail = [xy(p.pos + d * complex(math.cos(i * .1), -math.sin(i * .1)))
                     for i in range(14)]
            pg.draw.lines(s, "#ffe4a3", False, trail, 3)
            grip, tip = xy(p.pos + .25 * d), xy(p.pos + d)
            pg.draw.line(s, "#36222a", grip, tip, 10)
            pg.draw.line(s, "#bf7943", grip, tip, 6)
            pg.draw.circle(s, "#fcd691", tip, 4)
        elif p.slash:
            cleave = bool(p.build.ranks["Cleave"])
            sweep = cleave or p.build.mastery
            arc = math.tau if cleave and p.build.mastery else math.pi
            angle = (0.5 - p.slash / SWING_TIME) * arc * p.swing_direction if sweep else 0
            d = p.aim * complex(math.cos(angle), math.sin(angle))
            extension = 1 if sweep else math.sin(math.pi * p.slash / SWING_TIME)
            h = p.pos + d * (0.25 + 0.21 * extension)
            reach = (2.6 if p.build.holy else 2) * p.sword_scale * (0.6 + 0.4 * extension)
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
                [xy(h + 0.11j * d * p.sword_scale), xy(tip), xy(h - 0.11j * d * p.sword_scale)],
            )
            pg.draw.line(s, "#e8ad51", xy(h + 0.19j * d), xy(h - 0.19j * d), 6)
            if sweep:
                points = [
                    xy(
                        p.pos
                        + reach * d * complex(math.cos(i * 0.05 * p.swing_direction), math.sin(i * 0.05 * p.swing_direction))
                    )
                    for i in range(-15, 1)
                ]
                pg.draw.lines(
                    s, "#ffda55" if p.build.holy else "#97dbdf", False, points, 4
                )
        if p.charge and p.build.job == "Engineer":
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
    if getattr(g.run, "choosing_classes", False):
        if b.job:
            return
        if key == "buy":
            if buy(b, b.choice):
                b.ready = True
                player = g.players[g.run.builds.index(b)]
                b.apply(player)
                player.hp = min(b.maxhp, player.hp + (b.job == "Warden"))
                if all(v.job for v in g.run.builds):
                    g.run.choosing_classes = False
                    g.mode = "Playing"
            return
    if b.ready:
        if key in ("done", "buy"):
            b.ready = False
        return
    can_ready = b.stage in ("Shop", "Confirm")
    if key in ("up", "down"):
        b.choice = (b.choice + (1 if key == "down" else -1)) % (
            len(b.offers) + can_ready
        )
    elif key == "reroll" and b.stage == "Shop" and getattr(b, "refresh", False):
        b.refresh = False
        roll(b)
    elif can_ready and (key == "done" or (key == "buy" and b.choice == len(b.offers))):
        b.ready = True
        if all(v.ready for v in g.run.builds):
            if b.merchant:
                for player in g.players:
                    player.build.merchant = False
                g.mode = "Playing"
                g.dash_requests.clear()
            else:
                g.run.next_round()
    elif key == "buy":
        if b.stage == "Shop" and preview_item(b, b.offers[b.choice][0]):
            b.reveal_order.clear()
            return
        buy(b, b.choice)


def shop_axes(g, moves):
    for seat, b in zip(g.seats, g.run.builds):
        value = moves.get(seat, 0).imag
        axis = 1 if value > 0.55 else -1 if value < -0.55 else 0
        if axis and axis != b.axis:
            shop_command(g, b, "down" if axis > 0 else "up")
        b.axis = axis


def row_step(b):
    return min(33, 232 // max(1, len(rows(b))))


def shop_event(g, e, pads):
    if e.type == pg.MOUSEBUTTONDOWN and e.button == 1:
        for b, rect in panels(g):
            if rect.collidepoint(e.pos):
                y = e.pos[1] - rect.centery + 175
                if abs(e.pos[0] - rect.centerx) > min(rect.w - 12, 1040) // 2 - 12:
                    return
                index, offset = divmod(y - 80, row_step(b))
                if 0 <= index < len(rows(b)) and offset < row_step(b) - 2:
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


MATERIALS = {"Coin": "#ffce55", "Bone": "#ffeacf", "Blood": "#ff6767",
             "Artifact": "#d29aff", "Point": "#81e6e2"}


# Seven rows of seven pixels per badge, in catalogue order.
BADGES = {"Crucifix": bytes.fromhex("08087f08080808")}
for group, glyphs in [
    (CORE, "492a1c771c2a49 06143e6b6b3e00 2412097f091224 00367f7f3e1c08 7f494949412214 3e41410741713e"),
    (
        LOOT,
        """
    7f415549221408 00366b7f3e1c08 0a041a3e7f7f3e 63416363633e1c
    081c2a087f1c08 36221c081c2236 007f4949497f08 082a1c3e1c2a08
    7f634d59632a1c 080c7e033f1808 1c2200081c3e00 41221449142241
    08492a1c2a4908 366b77493e1c08 3e41554955413e 0c18307e0c1830 264c187e0c1832
    1c22223e3e3e1c 00122d417f0000 20482412244820 2a1c7f1c2a1c08
    1c22292d211e00 1c227f49417f00 7f557f557f551c 1c22454d51221c
    081c3e7f5d3e1c 001c2249221c00 081c3e087f2a49 3c42470771423c
    """,
    ),
    (
        EXTRA["Demolitionist"],
        "08087f08087f08 085d3e7f3e5d08 3e22087f08223e 3e490808081c1c 412a1c7f1c2a41 1c225d555d221c",
    ),
    (
        EXTRA["Engineer"],
        "2a5d6349635d2a 00632a77772222 082a1c3e7f557f 00017f7e181800 2a557f08552a08 0814220808087f 222222223e1c08",
    ),
    (
        EXTRA["Knight"],
        "0103060c581020 03060c18502040 0f1f3a74183020 41221408142222 082a6b7f773e1c 3e414949492214 361c087f081c08 60480630240300",
    ),
    (
        EXTRA["Alchemist"],
        "1c080814222a1c 1c080814223e1c 1c0808143e2a1c 2a1c2a7f2a1c2a "
        "081c3e081c3e08 081c087f081c08 3e41410741713e 1c22495d49221c "
        "1c22495d49221c 7f414949492214 0106123f180c08 41221408142241",
    ),
    (
        EXTRA["Warden"],
        "081c3e7f494949 001c1c7f1c1c00 55417f4149497f 085d2a7f2a5d08 7f63554955221c 083e7f7f3e1c08",
    ),
    (
        EXTRA["Scout"],
        """
    303030383e7e00 1e690408102040 1c22495d49221c 44221122112244 4141417f414141
    1c22495141221c 00002a7f2a0000 0008127f120800 01022478240201 01020408112244
    0102047f102040 00011e7f1e0100 001c3e7f7f3e1c
    """,
    ),
    ([("Amber",)], "1c3e5577553e1c"),
]:
    for offer, glyph in zip(group, glyphs.split(), strict=True):
        BADGES[offer[0]] = bytes.fromhex(glyph)


def icon(s, name, x, y, size):
    s.blit(badge(name, size), (x-size//2, y-size//2))


@lru_cache(maxsize=512)
def badge(name, size):
    tile = pg.Surface((32, 32), pg.SRCALPHA)
    dark = "#241f29"
    pg.draw.rect(tile, dark, tile.get_rect(), border_radius=7)
    color = MATERIALS.get(name)
    if name == "Coin":
        pg.draw.circle(tile, color, (16,16), 11)
        pg.draw.circle(tile, "#ab632b", (16,16), 8, 2)
        pg.draw.line(tile, dark, (16,12), (16,20), 3)
    elif name == "Bone":
        pg.draw.line(tile, color, (9,23), (23,9), 6)
        for pos in [(7,20),(12,25),(20,7),(25,12)]:
            pg.draw.circle(tile, color, pos, 4)
    elif name == "Blood":
        pg.draw.polygon(tile, color, [(16,3),(7,18),(25,18)])
        pg.draw.circle(tile, color, (16,18), 9)
        pg.draw.circle(tile, "white", (12,19), 2)
    elif name == "Artifact":
        pg.draw.polygon(tile, color, [(16,3),(27,15),(16,29),(5,15)])
        pg.draw.polygon(tile, "#763f9c", [(16,8),(22,15),(16,24)])
    elif name == "Point":
        pg.draw.line(tile, color, (6,16),(26,16), 6)
        pg.draw.line(tile, color, (16,6),(16,26), 6)
    else:
        palette = ["#ffa67b","#95dfdd","#fff09c","#c5afff","#aada84"]
        tint = palette[sum(map(ord, name)) % len(palette)]
        pg.draw.rect(tile, tint, tile.get_rect(), 2, border_radius=7)
        for row, bits in enumerate(BADGES.get(name, ())):
            for col in range(7):
                if bits & (64 >> col):
                    pg.draw.rect(tile, tint, (6+3*col, 6+3*row, 3, 3))
    return pg.transform.smoothscale(tile, (size, size))


def workshop(g, text, box, surface):
    from pygame import Color

    for i, (b, rect) in enumerate(panels(g)):
        tint = Color(("#66cbd4", "#ef8266", "#f8cf61", "#bca0ef")[i])
        x, y = rect.center
        y -= 175
        w = min(rect.w - 12, 1040)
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
                for key in ["Point", "Coin", "Bone", "Blood", "Artifact", "Crucifix"]
                if key != "Crucifix" or b.stage == "Shop"
            ),
            x,
            y + 40,
            18,
        )
        if b.ready:
            text("READY", x, y + 145, 43, tint)
            message = ("Waiting for class choices" if g.run.choosing_classes
                       else "Waiting for the others. Confirm to return.")
            text(message, x, y + 195, 22)
            continue
        text(("Merchant  /  " if b.merchant else "") + b.message, x, y + 63, 21, tint)
        step = row_step(b)
        for j, (name, desc, cap, cost) in enumerate(rows(b)):
            active = j == b.choice
            yy = y + 80 + step * j
            preview = preview_item(b, name) if b.stage == "Shop" else None
            if preview:
                name, desc, cap, cost = preview
                desc = "Rolling…"
            col = "#211c16" if active else "#ffedcf"
            box(tint if active else "#4c4035", x - w // 2 + 12, yy, w - 24, step - 2, 7)
            mid = yy + (step - 2) // 2
            left = x - w // 2 + 31
            if cost:
                icon(surface, name, left, mid, min(28, step - 3))
                for k, (material, amount) in enumerate(price(b, name, cost).items()):
                    xx = x + w//2 - 35 - k*54
                    icon(surface, material, xx-23, mid, min(24, step - 3))
                    text(amount, xx, mid, 21, col)
                if not preview and name in b.free_items:
                    desc = "FREE  /  " + desc
                name += f" {b.ranks[name]}/{cap}"
            line = f"{name}  /  {desc}"
            size = min(24, step - 2)
            free = w - 42 - (32 + 54*len(cost) if cost else 0)
            while pg.font.Font(None, size).size(line)[0] > free:
                size -= 1
            text(line, x + (16 - 27*len(cost) if cost else 0), mid, size, col)
        if b.stage in ("Blessing", "Confirm") and b.blessings:
            text("Your blessings", x, y + 230, 22, tint)
            names = sorted(set(b.blessings))
            for offset in range(0, len(names), 4):
                line = "   /   ".join(f"{n} x{b.blessings.count(n)}" for n in names[offset:offset+4])
                text(line, x, y + 257 + 5*offset, 21)
        controls = {
            "WASD": ("W/S   Space", "R"),
            "Arrows": ("Arrows   Right Shift", "/"),
        }
        select, reroll = controls.get(g.seats[i], ("Stick   A", "Y"))
        hint = select + (" buy" if b.stage == "Shop" else " select")
        if b.stage == "Shop":
            hint += f"    {reroll} Refresh x1" if getattr(b, "refresh", False) else ""
        text(hint, x, y + 330, 21)


def guide_pages():
    def entries(pool):
        return [
            (
                name,
                desc + (" / needs " + REQUIRES[name] if name in REQUIRES else ""),
                " + ".join("1+Ranks Pt" if k == "Point" else f"{n} {k}" for k, n in cost.items()),
                str(cap),
            )
            for name, desc, cap, cost in pool
        ]

    pages = {"Core": entries(CORE)}
    pages["Loot"] = entries(LOOT)
    pages["Classes"] = [(name, desc, "Free", "1") for name, desc in CLASSES.items()]
    for job, pool in EXTRA.items():
        pages[job] = entries([o for o in pool if o not in SCOUT_DASH]) + [
            ("Holy", HOLY_TRAITS[job], "Sacred Crucifix", "1")
        ]
    pages["Scout"] += entries(SCOUT_DASH)
    pages["Rarity"] = [
        (
            name,
            f"Speed {r.speed:g}x   HP {r.health:g}x   Dmg {r.damage:g}x   Atk {enc.attack_rate(name):g}x",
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
            " / ".join(str(enc.first_round(kind, level)) for level in range(4)),
            str(cost),
        )
        for kind, cost in sorted(enc.BASE.items(), key=lambda item: item[1])
    ]
    pages["Foes 1"], pages["Foes 2"] = enemies[:7], enemies[7:]
    pages["Bosses"] = [(enc.TITLES[k][0], v[3], str(v[1]), str(v[0])) for k, v in enc.BOSSES.items()]
    pages["Bosses"].append(
        (
            enc.TITLES["Thamiel"][0],
            "Defeat Vorgrim first. Dodge returning flames and break the guard.",
            "Optional",
            "Hall",
        )
    )
    pages["Bosses"].append(
        (
            enc.TITLES["Orrin"][0],
            "Bomb on Orange+ Thamiel portal. Dodge sentries and alternating lanes.",
            "Optional",
            "Void",
        )
    )
    pages["Classic"] = [
        ("+   Capacity", "Place one more bomb at a time", "Crate", "-"),
        ("R   Range", "Extend blast reach by one tile", "Crate", "-"),
        (">>   Speed", "Move faster until the speed limit", "Crate", "-"),
    ]
    return pages
