"""Optional sealed encounter in the side chamber of a hallway."""

import cmath
import math
import random

import pygame as pg

import tactics
import encounters

KIND = "Thamiel"
RAYS = tuple(cmath.rect(1, j * math.tau / 6) for j in range(6))
SLAM = 2.2


CRUCIFIX = "Sacred Crucifix"


def roll_rarity(threat):
    # Each threshold sets a floor and a fresh chance at the next tier.
    tiers = (
        (1, "Gray"),
        (100, "Red"),
        (1000, "Orange"),
        (10000, "Yellow"),
        (100000, "Blue"),
        (200000, "Purple"),
        (400000, "Striped Blue"),
        (800000, "Striped Purple"),
        (1600000, "Dark"),
        (3200000, "Demonic"),
    )
    for (low, base), (high, better) in zip(tiers, tiers[1:]):
        if threat < high:
            chance = 0.2 + 0.8 * (threat - low) / (high - low)
            return random.choices((base, better), (1 - chance, chance))[0]
    return tiers[-1][1]


def crucifix(s, x, y):
    pg.draw.circle(s, "#482034", (x, y), 24)
    pg.draw.circle(s, "#ffdf69", (x, y), 23, 2)
    for color, w in (("#9b482b", 10), ("#ffe29a", 6)):
        pg.draw.line(s, color, (x, y - 17), (x, y + 18), w)
        pg.draw.line(s, color, (x - 13, y - 8), (x + 13, y - 8), w)


class Shrine:
    def __init__(self, room, side):
        self.number = room.number
        mid = complex(*room.bounds.center)
        self.center = mid + side * 6.5
        self.treasure = mid - side * 6
        self.gate = {mid + side * 2, mid + side * 2 + 1j}
        self.demon = None

    def tick(self, r, living):
        if self.demon:
            if self.demon.hp > 0:
                return True
            if not self.gate <= r.g.floor:
                r.g.floor.update(self.gate)
                r.g.landscape = None
                if r.hint_time <= 0:
                    r.hint, r.hint_time = "Thamiel defeated", 2
            return False
        distance = min(abs(p.pos - self.center) for p in living)
        if distance > 1.15:
            if distance < 4:
                r.hint, r.hint_time = "Enter ring to awaken", 0.4
            return False

        rarity = "Gray" if r.round < 5 else roll_rarity(r.threat)
        self.demon = r.map.enemy(
            KIND, self.center, room=self.number, rarity=rarity, cooldown=1.1, roar=6
        )
        encounters.configure_boss(self.demon, r.g.level)
        encounters.scale_boss(self.demon, r.round, r.g.level)
        r.foes.append(self.demon)
        r.g.floor.difference_update(self.gate)
        r.g.landscape = None
        for i, p in enumerate(living):
            p.pos = self.center + complex(i % 4 - 1.5, 3 - i // 4)
            p.immune = max(p.immune, 1)
        summon(r, self.demon, "Demon", "Gray", 2)
        r.g.sound("roar")
        r.hint, r.hint_time = f"{rarity} Thamiel!", 2
        return True

    def paint(self, s, xy, t, font):
        x, y = xy(self.center)
        if self.demon:
            if self.demon.hp > 0:
                for z in self.gate:
                    a, b = xy(z)
                    for dy in range(-24, 30, 12):
                        pg.draw.line(
                            s, "#ef7144", (a - 30, b + dy), (a + 30, b + dy), 5
                        )
            return
        pg.draw.circle(s, "#2c2034", (x, y), 72)
        for radius in (58, 69):
            pg.draw.circle(s, "#efb272", (x, y), radius, 2)
        for j in range(12):
            d = cmath.rect(64, t * 0.3 + j * math.pi / 6)
            pg.draw.circle(s, "#ffe4a3", (x + d.real, y + d.imag), 3)
        sprite(s, x, y, t)
        label = font(22).render("AWAKEN THAMIEL", True, "#ffe4a3", "#2c2034")
        s.blit(label, label.get_rect(center=(x, y + 86)))


def summon(r, e, kind, rarity, count):
    for j in range(count):
        if sum(f.room == e.room for f in r.foes) >= 12:
            break
        offset = complex((-1 if j % 2 else 1) * 2.5, -3 if j < 2 else 3)
        add = r.map.enemy(
            kind, e.pos + offset, room=e.room, rarity=rarity, cooldown=1, wait=0.6
        )
        add.summoner = e
        r.foes.append(add)


def attack(r, e, dt):
    if e.phase >= 3 and not hasattr(e, "guard") and sum(f.room == e.room for f in r.foes) < 12:
        sites = [z for z in r.map.rooms[e.room].floor
                 if r.clear(z) and 1.5 < abs(z - e.pos) < 4 and r.line(e.pos, z)
                 and all(abs(z - p.pos) > 1 for p in r.alive())]
        if not sites:
            e.guard = None
        else:
            e.guard = r.map.enemy("Demon", random.choice(sites), room=e.room,
                                  rarity="Red", cooldown=1)
            r.foes.append(e.guard)
            r.hint, r.hint_time = "Defeat the red guard!", 2
    e.roar -= dt
    if e.roar <= 0:
        if (
            sum(getattr(a, "summoner", None) is e and a.kind == "Demon" for a in r.foes)
            < 4
        ):
            summon(r, e, "Demon", "Gray", 1)
        e.roar = 6
    if not e.cast:
        if e.cooldown <= 0:
            if e.ranged:
                aim = min(r.alive(), key=lambda p: abs(p.pos - e.pos)).pos
                count = 8 if r.g.level == 3 else 6
                if e.phase >= 4:
                    e.rays = tactics.fan(cmath.rect(1, r.elapsed), count + 2 * (e.phase - 2), 280)
                else:
                    e.rays = tactics.fan(tactics.unit(aim - e.pos), count, 150)
                tactics.start(e, "Solar fan", aim, 0.9)
            else:
                tactics.start(e, "Ritual slam", e.pos, 1, SLAM)
        return
    e.timer -= dt * e.attack_rate
    if e.timer > 0:
        return
    if e.ranged:
        for d in e.rays:
            tactics.shoot(r, e, d, 5)
    else:
        r.shake = 0.3
        r.fields.append(tactics.Field("Slam", e.pos, SLAM, 0, 0.18, e))
        if e.phase >= 2:
            for d in (1, -1, 1j, -1j):
                for i in range(1, 5):
                    r.fields.append(tactics.Field("Vent", e.pos + d*i, 0.65,
                                                 0.45 + i*0.12, 0.22, e))
                    r.fields.append(tactics.Field("Vent", e.pos + d*i, 0.65,
                                                 2 - i*0.12, 0.22, e))
        if e.rarity != "Gray" and sum(f.kind == "Bat" for f in r.foes) < 4:
            summon(r, e, "Bat", e.rarity, 4)
    e.ranged = not e.ranged
    e.cast = ""
    e.cooldown = 1.6 / (1 + 0.25 * (e.phase - 1))


def sprite(s, x, y, t, e=None):
    ink = "#211827"
    color = e.stats.color if e else "#877490"
    pg.draw.ellipse(s, ink, (x - 32, y + 14, 64, 15))
    y -= round(14 + 6 * math.sin(t * 3))
    pg.draw.circle(s, ink, (x, y), 27)
    pg.draw.circle(s, color, (x, y), 23)
    for side in (-1, 1):
        pg.draw.polygon(
            s,
            "#ffe2ae",
            [
                (x + side * 12, y - 18),
                (x + side * 32, y - 42),
                (x + side * 27, y - 12),
                (x + side * 19, y - 5),
            ],
        )
        pg.draw.line(s, ink, (x + side * 5, y), (x + side * 16, y - 4), 5)
        if e:
            pg.draw.circle(s, "#ff521a", (x + side * 11, y), 6)
            pg.draw.circle(s, "#ffe091", (x + side * 11, y), 3)
        pg.draw.line(s, ink, (x + side * 25, y + 17), (x - side * 12, y + 28), 14)
        pg.draw.line(s, color, (x + side * 25, y + 17), (x - side * 12, y + 28), 8)
        pg.draw.circle(s, color, (x + side * 33, y + 6), 7)
