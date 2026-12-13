"""Optional sealed encounter in the side chamber of a hallway."""

import cmath
import math
import random

import pygame as pg

import encounters
import tactics

KIND = "Ritual Demon"
RAYS = tuple(cmath.rect(1, j * math.tau / 6) for j in range(6))
SLAM = 2.2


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
                r.hint, r.hint_time = "Ritual broken", 2
            return False
        distance = min(abs(p.pos - self.center) for p in living)
        if distance > 1.15:
            if distance < 4:
                r.hint, r.hint_time = "Enter ring to awaken", 0.4
            return False

        rarity = random.choices(tuple(encounters.RARITIES), (70, 18, 8, 3, 1))[0]
        self.demon = r.map.enemy(
            KIND, self.center, room=self.number, rarity=rarity, cooldown=1.1, roar=6
        )
        r.foes.append(self.demon)
        r.g.floor.difference_update(self.gate)
        r.g.landscape = None
        for i, p in enumerate(living):
            p.pos = self.center + complex(i - 1.5, 3)
            p.immune = max(p.immune, 1)
        summon(r, self.demon, "Demon", "Gray", 2)
        r.g.sound("roar")
        r.hint, r.hint_time = f"{rarity} demon enraged!", 2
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
        label = font(22).render("AWAKEN", True, "#ffe4a3", "#2c2034")
        s.blit(label, label.get_rect(center=(x, y + 86)))


def summon(r, e, kind, rarity, count):
    for j in range(count):
        offset = complex((-1 if j % 2 else 1) * 2.5, -3 if j < 2 else 3)
        add = r.map.enemy(
            kind, e.pos + offset, room=e.room, rarity=rarity, cooldown=1, wait=0.6
        )
        add.summoner = e
        r.foes.append(add)


def attack(r, e, dt):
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
            tactics.start(
                e, "Six flames" if e.ranged else "Ritual slam", e.pos, 1, SLAM
            )
        return
    e.timer -= dt
    if e.timer > 0:
        return
    if e.ranged:
        for d in RAYS:
            tactics.shoot(r, e, d, 5)
    else:
        r.shake = 0.3
        r.fields.append(tactics.Field("Slam", e.pos, SLAM, 0, 0.18, e))
        if e.rarity != "Gray":
            summon(r, e, "Bat", e.rarity, 4)
    e.ranged = not e.ranged
    e.cast = ""
    e.cooldown = 1.6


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
