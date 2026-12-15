"""Rogue encounter pricing and composition. No rendering or map dependencies."""

from dataclasses import dataclass, replace
from itertools import combinations
import math
import random


ROUND_30_THREAT = 6_666_666


def grouped(value, precision=0):
    return f"{value:,.{precision}f}".replace(",", " ") if precision else f"{value:,}".replace(",", " ")


def threat(round_number, level=0):
    if level == 3 and round_number < 5:
        return (10, 26, 65, 125)[round_number - 1]
    if round_number < 5:
        return (1, 3, 5)[level] + (0, 18, 45, 100)[round_number - 1]
    if round_number <= 10:
        return (150, 225, 340, 500, 750, 1000)[round_number - 5]
    if round_number <= 30:
        return round(1000 * (ROUND_30_THREAT / 1000) ** ((round_number - 10) / 20))
    return round(ROUND_30_THREAT * 100 ** ((round_number - 30) / 19))


def base_threat(round_number):
    return threat(round_number)


BOSS_BASE_HP = (50, 75, 125, 187.5)


def scale_boss(e, number, level):
    if e.kind in BOSSES and e.boss and number == BOSSES[e.kind][0]:
        # Anchor all six debuts to the Red round-five boss on this difficulty.
        base = math.ceil(BOSS_BASE_HP[level]) * RARITIES["Red"].health
        hp = base * 4 ** (number // 5 - 1)
        # twins() doubles the shared pool when it creates the second body.
        e.hp = e.maxhp = hp // 2 if e.kind == "Slime King" else hp
    elif number > 5:
        digits = len(str(threat(number, level)))
        # Rarity and difficulty scale damage. Threat only adds durability.
        e.hp = e.maxhp = e.maxhp * (1 + digits) * (1 + digits / 5)


BASE = {"Slime": 1, "Demon": 1, "Skeleton": 5, "Big Demon": 20}


# Cost, base HP, speed and field guide.
CREATURES = {
    "Caterpillar": (3, 4, 1.3, "Blocks your path. Keep a lane open."),
    "Bat": (3, 1, 2.1, "Flies over crates. Step out of the dive line."),
    "Spider": (4, 2, 1.4, "Leaves slowing webs. Cross after the threads fade."),
    "Charger": (7, 3, 1.6, "Sidestep its rush. Wall impacts stun it."),
    "Shield Skeleton": (
        8,
        3,
        1.15,
        "Blocks front hits. Flank it or bait a missed bash.",
    ),
    "Necromancer": (12, 4, 1.1, "Interrupt its chant to prevent a skeleton revival."),
    "Burrower": (6, 2, 1.3, "Watch the moving dirt. Leave the emergence ring."),
    "Wisp": (6, 2, 1.8, "Floats over crates. Hit while charging a slow orb."),
    "Bombardier": (9, 3, 1.2, "Lure foes into its delayed blast and leave the ring."),
    "Mimicling": (3, 2, 1.7, "False coin. Back away when its teeth appear."),
    "Pack Howler": (8, 3, 1.6, "Hit during the howl before nearby foes rally."),
}
BASE.update({k: v[0] for k, v in CREATURES.items()})
# Debut, recurring price, scheduled HP, warning and response.
BOSSES = {
    "The Enraged Demon": (
        5,
        7,
        5,
        "Dodge the axe and move behind the fireball fan.",
    ),
    "Slime King": (10, 18, 12, "Leave landing rings and dodge repeated leaps."),
    "Bone Emperor": (15, 55, 22, "Follow gaps as bone rings reverse."),
    "The Forgotten Knight": (
        20,
        250,
        36,
        "Sidestep charges and flank after swings.",
    ),
    "Dungeon Heart": (25, 1600, 55, "Avoid vents and slip between pulses."),
    "The Abyss Lord": (
        30,
        12000,
        85,
        "Bait leaps and charges away from vents.",
    ),
}


VORGRIM = "The Enraged Demon"
TITLES = {
    "Orrin": ("Orrin, the Last Echo", "#ae8aff"),
    VORGRIM: ("Vorgrim the Enraged Demon", "#ef4056"),
    "Slime King": ("Gelmor the Slime Sovereign", "#97de50"),
    "Bone Emperor": ("Mordekhar the Bone Emperor", "#fff1cf"),
    "The Forgotten Knight": ("Valdrik the Forgotten Knight", "#74ace4"),
    "Dungeon Heart": ("Nythara the Heart of the Dungeon", "#ed569c"),
    "The Abyss Lord": ("Abaddon the Lord of the Abyss", "#ac74ed"),
    "Thamiel": ("Thamiel the Fallen Seraph", "#ffcf54"),
}
HARD_PHASES = (0.75, 0.50, 0.25)
THRESHOLDS = ((), (0.50,), HARD_PHASES, HARD_PHASES + (0.15,))
LAST_STAND = len(HARD_PHASES) + 2


def configure_boss(e, level):
    if e.kind == "Thamiel":
        hp = (20, 30, 50, 75)[level]
    else:
        tier = BOSSES[e.kind][0] // 5
        hp = math.ceil(BOSS_BASE_HP[level] * tier)
    e.hp = e.maxhp = hp * e.stats.health
    e.power = (1, 1.5, 2, 2.5)[level] * e.stats.damage
    e.intro = 2.0


def loot_count(count, level):
    if level != 3:
        return count
    return count + count // 2 + int(count % 2 and random.random() < 0.5)


def milestone(number):
    if number % 5:
        return None
    return next((k for k, v in BOSSES.items() if v[0] == min(number, 30)), None)


@dataclass(frozen=True)
class Rarity:
    color: str
    cost: int
    speed: float
    health: float
    damage: float
    loot: int


def rarity_price(cost):
    # Gray is the unit of currency, so any leftover budget is spendable.
    return (135 * cost + 50) // 100


# Even damage steps around the 1x baseline and 5x Yellow milestone.
# Above Yellow, approximate 25% compound growth with whole multipliers.
RARITIES = {
    "Gray": Rarity("#a0a1a1", rarity_price(1), 1, 1, 1, 1),
    "Red": Rarity("#ef4841", rarity_price(5), 1.25, 3, 2, 2),
    "Orange": Rarity("#ff922c", rarity_price(25), 1.35, 10, 4, 4),
    "Yellow": Rarity("#ffe446", rarity_price(125), 1.4, 30, 5, 8),
    "Blue": Rarity("#459aff", rarity_price(1000), 1.5, 100, 6, 16),
    "Purple": Rarity("#bf65ff", rarity_price(5000), 1.7, 500, 8, 32),
    "Striped Blue": Rarity("#348dff", rarity_price(25000), 1.8, 1000, 10, 64),
    "Striped Purple": Rarity("#531581", rarity_price(125000), 1.9, 2000, 12, 128),
    "Dark": Rarity("#27243d", rarity_price(625000), 2, 4000, 16, 256),
    "Demonic": Rarity("#c41659", rarity_price(3125000), 2.1, 8000, 20, 512),
}
# The Abyss Lord's palette is exclusive to its debut, outside normal promotions.
TIERS = tuple(RARITIES)
RARITIES["Abyss"] = replace(RARITIES["Striped Purple"], color="#074952")

STRIPES = {
    "Dark": "#acb4cf",
    "Demonic": "#ffbb38",
    "Abyss": "#31ffcd",
    "Striped Blue": "#08090f",
    "Striped Purple": "#ff203b",
}


@dataclass(frozen=True)
class Modifier:
    cost: int = 1
    health: float = 1
    loot: int = 1
    color: str = "#ffcf62"
    effect: str = "Gold beads / double HP"


MODIFIERS = {
    "Champion": Modifier(cost=5, loot=5, effect="+1 rarity / 5x promoted loot"),
    "Enraged": Modifier(
        3, color="#ff652e", effect="Orange flame / 20% faster, burning strike zones"
    ),
    "Windbound": Modifier(
        2, color="#edf5ff", effect="White spiral / leave the pull ring or take cover"
    ),
    "Armored": Modifier(
        3, color="#b79b7f", effect="Bronze / front hits quartered. Flank or bait a miss"
    ),
    "Frost": Modifier(2, color="#63eeff", effect="Cyan / avoid the slowing trail"),
    "Vampiric": Modifier(
        3, color="#bc1649", effect="Crimson / heals up to 1 HP per damaging hit"
    ),
    "Unstable": Modifier(
        3, color="#9984ff", effect="Violet / step between linked lightning marks"
    ),
}


def modifiers(names):
    return [MODIFIERS[n] for n in names.split("+") if n]


STYLES = ("Balanced", "Swarm", "Elites", "Ambush", "Siege", "Waves", "Champion")


@dataclass(frozen=True)
class Spawn:
    kind: str
    rarity: str = "Gray"
    modifier: str = ""
    keys: int = 0

    @property
    def cost(self):
        base = BOSSES[self.kind][1] if self.kind in BOSSES else BASE[self.kind]
        return (
            base
            * RARITIES[self.rarity].cost
            * math.prod(m.cost for m in modifiers(self.modifier))
        )


def unlock_round(kind):
    return 6 if kind == "Big Demon" else 1


def first_round(kind, level):
    number = unlock_round(kind)
    while threat(number, level) < BASE[kind]:
        number += 1
    return number


def attack_rate(rarity):
    tier = "Striped Purple" if rarity == "Abyss" else rarity
    return 1 + TIERS.index(tier) / 10


def roster(budget, number, previous=()):
    """Limit each room to 1–3 kinds while retaining an exact budget solution."""
    pool = [k for k, cost in BASE.items() if cost <= budget and unlock_round(k) <= number]
    if not pool:
        return []
    size = random.randint(1, min(3, len(pool), budget))
    if size == 1:
        valid = [k for k in pool if budget % BASE[k] == 0]
        return [random.choice([k for k in valid if k not in previous] or valid)]
    cheap = [k for k in pool if BASE[k] == 1]
    result = [random.choice([k for k in cheap if k not in previous] or cheap)]
    while len(result) < size:
        valid = [k for k in pool if k not in result and
                 BASE[k] + sum(BASE[j] for j in result) <= budget]
        if not valid:
            break
        result.append(random.choice([k for k in valid if k not in previous] or valid))
    return result


def plan(budget, number, style, defeated=(), level=0, previous=(), limit=3):
    tiers = TIERS if level == 3 else TIERS[:-1]

    def palette(mod):
        # Champion pays its modifier cost on the original tier.
        return tiers[:-1] if "Champion" in mod else tiers

    group = []
    # Roll a small shared palette once per room. Integer pricing applies
    # before inclusion, even when two auras are rolled.
    mods = [""]
    if number >= 6:
        mods += random.sample(list(MODIFIERS), 3)
    if style == "Champion" and "Champion" not in mods:
        mods.append("Champion")
    if number >= 16:
        mods += ["+".join(pair) for pair in combinations(mods[1:], 2)]
    if defeated and (style == "Rematch" or random.random() < 0.12):
        echoes = [
            Spawn(k, rarity, m)
            for k, (debut, *_) in BOSSES.items()
            if k in defeated and number > debut
            for m in mods
            for rarity in palette(m)
            if "+" not in m and (rarity != "Gray" or budget < Spawn(k, "Red").cost)
        ]
        echoes = [s for s in echoes if s.cost <= budget]
        if echoes:
            floor = max(e.cost for e in echoes) // 3
            pick = random.choice([s for s in echoes if s.cost >= floor])
            group.append(pick)
            budget -= pick.cost
    kinds = roster(budget, number, previous)[:limit-len(group)]
    if style == "Champion" and budget >= 5 and not group:
        # Keep five points available for a promoted opener.
        kinds = [random.choice(("Demon", "Slime"))] + [
            k for k in kinds if BASE[k] > 1 and BASE[k] <= (budget-5)//2
        ][:limit-1]
    choices = [
        Spawn(k, rarity, m)
        for k in kinds
        if number >= unlock_round(k)
        for m in mods
        for rarity in palette(m)
    ]
    prices = [(s, s.cost) for s in choices if s.cost <= budget]
    share = {"Swarm": 18, "Waves": 12, "Elites": 1, "Champion": 1}.get(style, 5)
    target = budget / share
    # Reserve one affordable spawn per selected kind, then spend the remainder.
    required = sorted(kinds, key=BASE.get, reverse=True)
    if style == "Champion" and not group and budget >= 5:
        required = kinds.copy()
    while budget:
        pool = [(s, c) for s, c in prices if c <= budget]
        if required:
            kind = required.pop(0)
            limit = budget - sum(BASE[k] for k in required)
            pool = [(s,c) for s,c in pool if s.kind == kind and c <= limit]
        if style == "Champion" and not group:
            pool = [p for p in pool if "Champion" in p[0].modifier] or pool
        elif style == "Elites":
            best = max(tiers.index(s.rarity) for s,c in pool)
            pool = [(s,c) for s,c in pool if tiers.index(s.rarity) == best]
        elif style == "Siege":
            pool = [
                p for p in pool if p[0].kind in ("Skeleton", "Wisp", "Bombardier")
            ] or pool
        elif style == "Swarm" and budget <= 18000:
            pool = [
                p for p in pool if p[0].kind in ("Demon", "Slime", "Bat", "Spider")
            ] or pool
        elif random.random() < 0.58:
            pool = [p for p in pool if not p[0].modifier] or pool
        target = min(target, budget)
        nearest = min(abs(math.log(c / target)) for _, c in pool)
        pick = random.choice(
            [s for s, c in pool if abs(math.log(c / target)) <= nearest + 0.35]
        )
        group.append(pick)
        budget -= pick.cost
    return group
