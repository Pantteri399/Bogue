"""Rogue encounter pricing and composition. No rendering or map dependencies."""

from dataclasses import dataclass
from itertools import combinations
import math
import random


def threat(round_number, level=0):
    return base_threat(round_number) + (0, 2, 4, 4)[level]


def base_threat(round_number):
    value = 1
    for _ in range(1, min(round_number, 5)):
        value = math.ceil(value * 1.25)
    x = round_number - 5
    if x <= 0:
        return value
    if x == 25:
        return 150_000
    # Accelerate log growth gradually, then continue at the terminal rate.
    curvature = (math.log(150_000 / value) - 25 * 0.24) / 625
    growth = x**2 if x < 25 else 50 * x - 625
    return math.ceil(value * math.exp(0.24 * x + curvature * growth))


BASE = {"Slime": 1, "Demon": 1, "Skeleton": 5, "Big Demon": 20}


# Cost, base HP, speed and field guide.
CREATURES = {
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
        hp = math.ceil((50, 75, 125, 187.5)[level] * tier)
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


RARITIES = {
    "Gray": Rarity("#a0a1a1", 1, 1, 1, 1, 1),
    "Red": Rarity("#ef4841", 5, 1.25, 3, 1.5, 2),
    "Orange": Rarity("#ff922c", 25, 1.35, 10, 2, 4),
    "Yellow": Rarity("#ffe446", 125, 1.4, 30, 2.25, 8),
    "Blue": Rarity("#459aff", 1000, 1.5, 100, 2.5, 16),
    "Purple": Rarity("#bf65ff", 5000, 1.7, 500, 3.5, 32),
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
    return 1 + tuple(RARITIES).index(rarity) / 10


def plan(budget, number, style, defeated=(), level=0):
    tiers = tuple(RARITIES) if level == 3 else tuple(RARITIES)[:-1]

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
    if defeated and random.random() < 0.12:
        echoes = [
            Spawn(k, rarity, m)
            for k, (debut, *_) in BOSSES.items()
            if k in defeated and number > debut
            for m in mods
            for rarity in palette(m)
            if "+" not in m
        ]
        echoes = [s for s in echoes if s.cost <= budget]
        if echoes:
            floor = max(e.cost for e in echoes) // 3
            pick = random.choice([s for s in echoes if s.cost >= floor])
            group.append(pick)
            budget -= pick.cost
    choices = [
        Spawn(k, rarity, m)
        for k in BASE
        if number >= unlock_round(k)
        for m in mods
        for rarity in palette(m)
    ]
    prices = [(s, s.cost) for s in choices if s.cost <= budget]
    share = {"Swarm": 18, "Waves": 12, "Elites": 1, "Champion": 1}.get(style, 5)
    target = budget / share
    while budget:
        pool = [(s, c) for s, c in prices if c <= budget]
        if style == "Champion" and not group:
            pool = [p for p in pool if "Champion" in p[0].modifier] or pool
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
