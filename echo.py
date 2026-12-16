"""Orrin's temporary arena. The outside simulation pauses until shard pickup."""

import math
import cmath
import pygame as pg
import tactics
import encounters

BOSS = "Orrin"
GUARD = "Void Sentry"
SHARD = "Void Shard"


class Dimension:
    center = 10 + 7j

    def __init__(self, r, rarity):
        self.positions = [p.pos for p in r.g.players]
        self.saved = []
        for obj, names in (
            (
                r,
                "foes loot orbits pools antidotes devices throws beams firebolts shots fields effects waves explosions cracked graves torches popups portals",
            ),
            (r.g, "floor crates bombs fire"),
        ):
            for name in names.split():
                value = getattr(obj, name)
                self.saved.append((obj, name, value))
                setattr(obj, name, type(value)())
        self.time = r.g.time
        r.g.landscape = None
        r.left = r.top = 0
        r.g.floor = {
            self.center + complex(x, y)
            for x in range(-5, 6)
            for y in range(-5, 6)
            if math.hypot(x, y) <= 5.5
        }
        for i, p in enumerate(r.alive()):
            p.pos = self.center + complex(i % 4 - 1.5, 4 - i // 4)
            p.immune = 2
        e = r.map.enemy(BOSS, self.center, rarity=rarity, boss=True)
        e.hp = e.maxhp = 2 * (20, 30, 50, 75)[r.g.level] * e.stats.health
        e.power = 1.25 * (1, 1.5, 2, 2.5)[r.g.level] * e.stats.damage
        encounters.scale_boss(e, r.round, r.g.level)
        e.intro = 1.5
        e.squads = e.lane = 0
        e.lane_time = 0
        r.foes.append(e)
        r.hint, r.hint_time = encounters.TITLES[BOSS][0], 2

    def leave(self, r):
        for obj, name, value in self.saved:
            setattr(obj, name, value)
        for p, z in zip(r.g.players, self.positions):
            p.pos = z
            p.immune = 2
        r.g.time = self.time
        r.g.landscape = r.dimension = None
        r.follow_party()


def enter(r, p):
    if r.locked or r.dimension or not p.alive:
        return False
    for z, rarity in r.portals.items():
        if abs(p.pos - z) <= 1:
            del r.portals[z]
            r.dimension = Dimension(r, rarity)
            return True
    return False


def attack(r, e, dt):
    while e.squads < min(2, e.phase - 1):
        for sign in (-1, 1):
            z = e.pos + 3 * sign * (1j if e.squads else 1)
            r.foes.append(r.map.enemy(GUARD, z, rarity=e.rarity))
        e.squads += 1
    if e.phase >= 4:
        e.lane_time -= dt
        if e.lane_time <= 0:
            e.lane ^= 1
            for j in range(4):
                tactics.shoot(r, e, cmath.rect(1, (2 * j + e.lane) * math.pi / 4), 6)
            e.lane_time = 0.48 if e.phase == 5 else 0.68
    if not e.cast:
        if e.cooldown <= 0:
            if e.ranged:
                aim = min(r.alive(), key=lambda p: abs(p.pos - e.pos)).pos
                e.rays = tactics.fan(tactics.unit(aim - e.pos), 8 + e.phase, 280)
                tactics.start(e, "Solar fan", aim, 0.85)
            else:
                tactics.start(e, "Ritual slam", e.pos, 0.95, 2.5)
        return
    e.timer -= dt * e.attack_rate
    if e.timer <= 0:
        if e.ranged:
            for d in e.rays:
                tactics.shoot(r, e, d, 5.5)
        else:
            r.fields.append(tactics.Field("Slam", e.pos, 2.5, 0, 0.2, e))
        e.ranged = not e.ranged
        e.cast = ""
        e.cooldown = 0.75


def sentry(r, e, target, dt):
    delta = target.pos - e.pos
    if e.cast:
        e.timer -= dt
        if e.timer <= 0:
            for p in r.alive():
                d = p.pos - e.pos
                if abs(d) <= 3 and (d * e.facing.conjugate()).real >= 0:
                    r.hurt(p, 5 * e.stats.damage, e)
            e.cast = ""
            e.swing = 0.32
            e.cooldown = 2
    elif abs(delta) <= 2.9:
        if e.cooldown <= 0:
            tactics.start(e, "Swing", target.pos, 1.5, 3)
    else:
        e.facing = tactics.unit(delta)
        z = e.pos + e.facing * dt * e.stats.speed
        if abs(z - r.dimension.center) <= 4:
            e.pos = z


def sprite(s, x, y, e, t):
    if e.kind == BOSS:
        for i in range(8):
            pg.draw.circle(
                s,
                (14 - i * 2, 7 - i, 28 - i * 4),
                (x, y),
                86 - i * 5 + round(3 * math.sin(4 * t)),
            )
        for sign in (-1, 1):
            pg.draw.ellipse(s, "#dccfff", (x + sign * 16 - 4, y - 8, 8, 17))
        return
    pg.draw.circle(s, e.stats.color, (x, y), 87, 5)
    pg.draw.polygon(
        s,
        "#241639",
        [
            (x - 72, y - 52),
            (x, y - 82),
            (x + 72, y - 52),
            (x + 54, y + 65),
            (x - 54, y + 65),
        ],
    )
    pg.draw.rect(s, "#080613", (x - 38, y - 53, 76, 65), border_radius=18)
    pg.draw.line(s, "#da92ff", (x - 24, y - 25), (x + 24, y - 25), 6)
    d = e.facing * cmath.rect(1, e.swing * 9 - 1.4 if e.swing else 0)
    for color, w in (("#582e88", 18), ("#dfbaff", 7)):
        pg.draw.line(s, color, (x, y), (x + d.real * 140, y + d.imag * 140), w)
