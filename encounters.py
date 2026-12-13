"""Rogue encounter pricing and composition. No rendering or map dependencies."""

from dataclasses import dataclass
import math
import random


def threat(round_number):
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
    "Red": Rarity("#ef4841", 5, 1.25, 1.5, 1, 2),
    "Orange": Rarity("#ff922c", 25, 1.3, 2.25, 1, 4),
    "Yellow": Rarity("#ffe446", 125, 1.4, 5, 2.5, 8),
    "Blue": Rarity("#459aff", 1000, 1.5, 16, 5, 16),
}


@dataclass(frozen=True)
class Modifier:
    cost: int = 1
    health: float = 1
    loot: int = 1


MODIFIERS = {"": Modifier(), "Champion": Modifier(cost=5, health=2)}
STYLES = ("Balanced", "Swarm", "Elites", "Ambush", "Siege", "Waves", "Champion")


@dataclass(frozen=True)
class Spawn:
    kind: str
    rarity: str = "Gray"
    modifier: str = ""

    @property
    def cost(self):
        return (
            BASE[self.kind] * RARITIES[self.rarity].cost * MODIFIERS[self.modifier].cost
        )


def plan(budget, number, style):
    choices = [
        Spawn(kind, rarity, mod)
        for kind in BASE
        if kind != "Big Demon" or number > 5
        for rarity in RARITIES
        for mod in MODIFIERS
        if not mod or style == "Champion"
    ]
    share = {"Swarm": 18, "Waves": 12, "Elites": 1, "Champion": 1}.get(style, 5)
    target = budget / share
    group = []
    while budget:
        pool = [s for s in choices if s.cost <= budget]
        if style == "Champion" and not group:
            pool = [s for s in pool if s.modifier] or pool
        elif style == "Siege":
            pool = [s for s in pool if s.kind == "Skeleton"] or pool
        elif style == "Swarm" and budget <= 18000:
            pool = [s for s in pool if s.kind in ("Demon", "Slime")]
        # Favor affordable clusters without leaving thousands of cheap units.
        target = min(target, budget)
        nearest = min(abs(math.log(s.cost / target)) for s in pool)
        pick = random.choice(
            [s for s in pool if abs(math.log(s.cost / target)) <= nearest + 0.55]
        )
        group.append(pick)
        budget -= pick.cost
    return group
