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
                "foes loot orbits devices throws beams firebolts shots fields effects waves explosions cracked graves torches popups portals",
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
            for x in range(-7, 8)
            for y in range(-7, 8)
            if math.hypot(x, y) <= 7.5
        }
        for i, p in enumerate(r.alive()):
            p.pos = self.center + complex(i - 1.5, 4)
            p.immune = 2
        e = r.map.enemy(BOSS, self.center, rarity=rarity, boss=True)
        e.hp = e.maxhp = 2 * (20, 30, 50, 75)[r.g.level] * e.stats.health
        encounters.scale_boss(e, r.round, r.g.level, r.threat)
        e.power = 1.25 * (1, 1.5, 2, 2.5)[r.g.level] * e.stats.damage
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


def orbit(e):
    elapsed = e.enrage
    radius = 7.5 - min(1, elapsed / 1.5)
    for i in range(32):
        yield e.pos + cmath.rect(radius, i * math.tau / 32 + elapsed * .72)


def attack(r, e, dt):
    if e.hp <= e.maxhp / 2:
        if not hasattr(e, "enrage"):
            e.enrage = 0
            r.hint, r.hint_time = "Orrin enrages! Move inward", 2
            r.g.sound("roar")
        e.enrage += dt
        if e.enrage >= 1.5:
            for p in r.alive():
                if any(abs(p.pos - z) <= 1 for z in orbit(e)):
                    r.hurt(p, e.power, e)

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
    if e.swing > 0:
        return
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
    elif abs(delta) <= 3:
        if e.cooldown <= 0:
            tactics.start(e, "Swing", target.pos, 1.0, 3)
    else:
        e.facing = tactics.unit(delta)
        z = e.pos + e.facing * dt * e.stats.speed
        if abs(z - r.dimension.center) <= 5.9:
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
    # Layered indigo mantle with a recessed mask and ruby clasps.
    bob = round(4 * math.sin(t * 3))
    y += bob
    for side in (-1, 1):
        for j in range(3):
            u = x + side * (44 + j * 9)
            v = y - 22 + j * 29
            pg.draw.ellipse(s, "#120650", (u-29, v-33, 58, 76))
            pg.draw.arc(s, "#4328cb", (u-28, v-32, 56, 68), .3, 3, 6)
        pg.draw.circle(s, "#ce0873", (x+side*64, y+5), 7)
    pg.draw.ellipse(s, "#25109b", (x-59,y-81,118,148))
    pg.draw.ellipse(s, "#100544", (x-51,y-64,102,131))
    pg.draw.ellipse(s, "#030115", (x-36,y-52,72,97))
    for j in (-1, 1):
        pg.draw.line(s, "#ff399d", (x+j*8,y-18), (x+j*23,y-24), 6)
    for v in (-57,47):
        pg.draw.polygon(s, "#ed087e", [(x,y+v-14),(x+11,y+v),(x,y+v+14),(x-11,y+v)])
        pg.draw.circle(s, "#ffa1da", (x-2,y+v-4), 3)


def blade(s, xy, e):
    angle = -math.pi/2 if e.cast else .72
    if e.swing > 0:
        angle = math.pi * (.5 - e.swing / .32)
    d = e.facing * cmath.rect(1, angle)
    hand = e.pos + d * 1.1
    def at(a, b=0):
        return xy(hand + d * complex(a,b))
    pg.draw.polygon(s, "#9161ff", [at(.1,-.16),at(1.55,-.09),at(1.9),at(1.55,.09),at(.1,.16)])
    pg.draw.line(s, "#fff0ff", at(.12), at(1.88), 5)
    pg.draw.line(s, "#ff2789", at(.14,-.33), at(.14,.33), 9)
    pg.draw.circle(s, "#371ca0", at(-.1), 15)
    pg.draw.circle(s, "#df4eaa", at(-.1), 7)
