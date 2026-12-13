"""The ascent. Coordinates are in world squares, with north at decreasing y."""

import math
import random
from collections import Counter
from dataclasses import dataclass
import pygame as pg

HEIGHT = 61
GATES = (52, 42, 32, 22, 12)
DIR = (1, -1, 1j, -1j)
LOOT = {"Coin": "#f6c859", "Blood": "#d34d48", "Bone": "#f7ecdb", "Artifact": "#b997ff"}
HP = {"Demon": 1, "Slime": 1, "Skeleton": 2, "Big Demon": 5, "Burrower": 2}


def cell(z):
    return complex(math.floor(z.real + 0.5), math.floor(z.imag + 0.5))


def unit(z):
    return z / abs(z) if z else 1j


@dataclass
class Enemy:
    kind: str
    pos: complex
    goal: complex | None = None
    facing: complex = 1j
    wait: float = 0
    cooldown: float = 0
    immune: float = 0
    windup: float = 0
    roar: float = 4
    flash: float = 0
    rally: object = None

    def __post_init__(self):
        self.hp = HP[self.kind]

    @property
    def big(self):
        return self.kind == "Big Demon"


class Ascent:
    def __init__(self, g):
        self.top = HEIGHT - 15
        self.cracked = set()
        self.loot = []
        self.bag = Counter()
        self.shots = []
        self.effects = []
        self.foes = []
        self.progress = 0
        self.elapsed = 0
        self.hint = ""
        self.hint_time = 0
        g.players = g.players[: len(g.seats)]
        for i, p in enumerate(g.players):
            p.pos = complex([10, 8, 12, 6][i], 58)
            p.hp = 5
            p.immune = 0
        g.floor = {complex(x, y) for y in range(HEIGHT) for x in range(21)}
        g.crates = set()
        # Continuous cross-walls require a breach. Leave wide approach lanes.
        for n, y in enumerate(GATES):
            for x in range(21):
                z = complex(x, y)
                if x in (0, 20) or (x % 5 == 0 and x != 10 and random.random() < 0.6):
                    g.floor.remove(z)
                else:
                    g.crates.add(z)
            for x in (2, 6, 14, 18):
                a = complex(x, y - random.choice((3, 4, 5)))
                g.floor.difference_update((a, a + 1))
                g.crates.add(a + 1j)
            for x in range(21):
                for dy in (2, 7):
                    if random.random() < 0.27 and x not in (9, 10, 11):
                        g.crates.add(complex(x, y - dy))
            for k, kind in enumerate(
                [
                    ("Demon", "Slime"),
                    ("Slime", "Skeleton"),
                    ("Burrower", "Demon"),
                    ("Skeleton", "Demon", "Slime"),
                    ("Skeleton", "Slime"),
                ][n]
            ):
                self.foes.append(Enemy(kind, complex([4, 16, 10][k], y - 6)))
        for x in (2, 5, 15, 18):
            g.crates.add(complex(x, 55))
        self.foes.extend([Enemy("Slime", 3 + 54j), Enemy("Big Demon", 9.5 + 5.5j)])
        self.g = g

    def break_box(self, z):
        if z in self.g.crates:
            self.g.crates.remove(z)
            self.cracked.discard(z)
            self.loot.append((z, "Coin"))

    def bone_hit(self, z):
        if z in self.cracked:
            self.break_box(z)
        else:
            self.cracked.add(z)

    def alive(self):
        return [p for p in self.g.players if p.alive]

    def hurt(self, p, amount=1):
        if p.alive and p.immune <= 0:
            p.hp = max(0, p.hp - amount)
            p.alive = p.hp > 0
            p.immune = 1.35
            self.g.sound(165)

    def route(self, e, target):
        # The giant uses half-integer centers and needs a clear 2x2 footprint.
        start = e.pos
        grid = self.g
        queue = [(start, None)]
        seen = {start}
        best = abs(target - start)
        step = None
        for z, first in queue:
            dist = abs(z - target)
            if dist < best:
                best, step = dist, first
                if best < (0.8 if e.big else 0.5):
                    break
            for d in DIR:
                m = z + d
                if m in seen:
                    continue
                seen.add(m)
                if e.big:
                    if any(
                        m + offset not in grid.floor
                        for offset in (-0.5 - 0.5j, 0.5 - 0.5j, -0.5 + 0.5j, 0.5 + 0.5j)
                    ):
                        continue
                elif not grid.free(m):
                    continue
                queue.append((m, m if first is None else first))
        return step

    def summon(self, boss):
        # Flood from the caller so every reinforcement can physically reach it.
        q = [cell(boss.pos)]
        seen = set(q)
        count = 0
        for z in q:
            if (z.imag < self.top - 1.6 or z.imag > self.top + 15.6) and self.g.free(z):
                self.foes.append(Enemy("Demon", z, rally=boss))
                count += 1
                if count == 2:
                    break
            for d in DIR:
                if z + d not in seen and self.g.free(z + d):
                    seen.add(z + d)
                    q.append(z + d)
        if count == 0:
            # At the summit, enter over the north edge if the last gate is sealed.
            for z in [m for m in q if m.imag == 0 and self.g.free(m)][:2]:
                self.foes.append(Enemy("Demon", z - 2j, goal=z, rally=boss))
                count += 1
        if not count:
            return False
        self.hint = "Roar! Demons approaching"
        self.hint_time = 2
        self.g.sound(125)
        return True

    def slam(self, e):
        def inside(z):
            v = z - e.pos
            return abs(v) <= 2 and (v * e.facing.conjugate()).real >= 0

        for p in self.alive():
            if inside(p.pos):
                self.hurt(p, 2)
        for z in list(self.g.crates):
            if inside(z):
                self.break_box(z)
        self.effects.append((e.pos, e.facing, 0.36))
        self.g.sound(110)

    def update_enemy(self, e, dt):
        living = self.alive()
        if not living:
            return
        target = min(living, key=lambda p: abs(p.pos - e.pos))
        diff = target.pos - e.pos
        distance = abs(diff)
        if e.rally and (e.rally.hp <= 0 or abs(e.rally.pos - e.pos) < 2.3):
            e.rally = None
        if not e.rally and distance > 11:
            return
        e.wait -= dt
        e.cooldown -= dt
        e.flash -= dt
        if e.big:
            e.roar -= dt
            if e.roar <= 0 and not e.windup:
                e.roar = 16 if self.summon(e) else 1
            if e.windup:
                e.windup = max(0, e.windup - dt)
                if not e.windup:
                    self.slam(e)
                    e.cooldown = 1.7
                return
        if e.goal is None:
            e.facing = unit(diff)
            if e.big and distance <= 2 and e.cooldown <= 0:
                e.windup = 0.78
                return
            if e.kind == "Skeleton" and distance < 7 and e.cooldown <= 0:
                if all(cell(e.pos + diff * j / 24) in self.g.floor for j in range(25)):
                    self.shots.append((e.pos, e.facing * 5.1, 2.4))
                    e.cooldown = 2.25
                    e.flash = 0.25
                    e.wait = 0.32
                    self.g.sound(370)
            if not e.big and distance < 0.91:
                if e.cooldown <= 0:
                    self.hurt(target)
                    e.flash = 0.24
                    e.cooldown = 1.2
                return
            if e.wait > 0:
                return
            if e.big and distance <= 1.36:
                return
            if (
                e.kind == "Skeleton"
                and 3 < distance < 5
                and e.cooldown > 0
                and e.flash > 0
            ):
                return
            e.goal = self.route(e, e.rally.pos if e.rally else target.pos)
            if e.goal is None:
                e.wait = 0.4
                return
            d = e.goal - e.pos
            if (
                e.kind == "Slime"
                and all(not self.g.free(e.goal + s * d * 1j) for s in (-1, 1))
                and random.random() < 0.45
            ):
                e.goal = None
                e.wait = 0.48
                e.flash = 0.32
                return
            e.facing = d
        speed = {
            "Demon": 1.55,
            "Skeleton": 1.15,
            "Slime": 2.7,
            "Big Demon": 1.08,
            "Burrower": 2.6,
        }[e.kind]
        step = speed * dt * (0.85, 1, 1.15)[self.g.level]
        if abs(e.goal - e.pos) <= step:
            e.pos = e.goal
            e.goal = None
            if e.kind == "Slime":
                e.wait = random.uniform(0.25, 0.65)
            if e.kind == "Burrower":
                e.wait = 0.22
        else:
            e.pos += unit(e.goal - e.pos) * step
        if e.big:
            for z in list(self.g.crates):
                v = z - e.pos
                if abs(v.real) < 1.4 and abs(v.imag) < 1.4:
                    self.break_box(z)

    def tick(self, dt, moves):
        g = self.g
        self.elapsed += dt
        self.hint_time -= dt
        self.effects = [(z, d, t - dt) for z, d, t in self.effects if t > dt]
        for i, p in enumerate(g.players):
            if not p.alive:
                continue
            p.immune -= dt
            old = p.pos
            d = moves.get(g.seats[i], 0)
            g.walk(p, d / max(1, abs(d)) * p.travel_distance(dt))
            if any(abs(q.pos.imag - p.pos.imag) > 8 for q in self.alive()):
                p.pos = old
                self.hint = "Stay together"
                self.hint_time = 0.7
            travel = p.pos - old
            if travel:
                p.facing = unit(travel)
            p.stride = p.stride + abs(travel) * math.pi if travel else 0
            if cell(p.pos) in g.fire or cell(old) in g.fire:
                self.hurt(p)
        living = self.alive()
        if living:
            self.top = max(
                0, min(HEIGHT - 15, sum(p.pos.imag for p in living) / len(living) - 7)
            )
        for e in self.foes[:]:
            e.immune -= dt
            if e.immune <= 0 and any(
                abs(z - e.pos) < (1.38 if e.big else 0.73) for z in g.fire
            ):
                e.hp -= 1
                e.immune = 0.45
                if e.hp <= 0:
                    self.foes.remove(e)
                    loot = {
                        "Skeleton": "Bone",
                        "Demon": "Blood",
                        "Big Demon": "Blood",
                        "Burrower": "Coin",
                    }.get(e.kind)
                    if (
                        e.kind == "Slime"
                        and random.random() < (0.01, 0.03, 0.05)[g.level]
                    ):
                        loot = "Artifact"
                    if loot:
                        self.loot.append((e.pos, loot))
                    continue
            self.update_enemy(e, dt)
        shots = []
        for z, v, t in self.shots:
            z += v * dt
            m = cell(z)
            if m not in g.floor or t <= dt:
                continue
            if m in g.crates:
                self.bone_hit(m)
                continue
            for p in self.alive():
                if abs(z - p.pos) < 0.5:
                    self.hurt(p)
                    break
            else:
                shots.append((z, v, t - dt))
        self.shots = shots
        living = self.alive()
        for z, item in self.loot[:]:
            if any(abs(p.pos - z) < 0.76 for p in living):
                self.loot.remove((z, item))
                self.bag[item] += 1
                g.sound(1050)
                if item == "Artifact":
                    for p in living:
                        p.radius += 1
        if living:
            self.progress = max(
                0, min(100, int(100 * (58 - max(p.pos.imag for p in living)) / 56.5))
            )
        if not living or all(p.pos.imag < 1.5 for p in living):
            g.mode = "Finished"
            g.result = "Summit reached!" if living else "Run over"
            g.sound(940 if living else 145)

    def paint(self, s, xy, font):
        dark = "#242427"

        def label(z, msg, color):
            x, y = xy(z)
            im = font(25).render(msg, True, color)
            s.blit(im, im.get_rect(center=(x, y)))

        for y in GATES:
            if self.top - 1 < y < self.top + 16:
                for x in range(1, 21, 3):
                    z = complex(x, y)
                    if z in self.g.crates:
                        a, b = xy(z)
                        pg.draw.lines(
                            s,
                            "#ffe199",
                            False,
                            [(a - 10, b + 6), (a, b - 6), (a + 10, b + 6)],
                            4,
                        )
        for z in self.cracked:
            x, y = xy(z)
            pg.draw.lines(
                s,
                dark,
                False,
                [(x - 9, y - 25), (x + 6, y - 9), (x - 6, y + 4), (x + 11, y + 25)],
                5,
            )
        if self.top < 2:
            pg.draw.rect(s, "#50634e", (0, -round(self.top * 60), 1260, 120))
            for x in (3, 10, 17):
                label(x + 0.5j, "EXIT", "#fff3b7")
        for z, item in self.loot:
            x, y = xy(z)
            y += int(math.sin(4 * self.elapsed + x) * 3)
            pg.draw.circle(s, dark, (x, y), 16)
            col = LOOT[item]
            if item == "Coin":
                pg.draw.circle(s, col, (x, y), 12)
                pg.draw.circle(s, "#b6762c", (x, y), 8, 2)
            elif item == "Bone":
                bone(s, x, y, 0.75)
            else:
                pg.draw.polygon(
                    s, col, [(x, y - 14), (x + 10, y + 3), (x, y + 12), (x - 10, y + 3)]
                )
        for z, v, _ in self.shots:
            bone(s, *xy(z), self.elapsed * 10)

        def arc(z, d, color, width):
            x, y = xy(z)
            angle = math.atan2(d.imag, d.real)
            points = [
                (
                    x + 120 * math.cos(angle + i * math.pi / 40),
                    y + 120 * math.sin(angle + i * math.pi / 40),
                )
                for i in range(-20, 21)
            ]
            pg.draw.lines(s, color, True, points, width)

        for z, d, t in self.effects:
            arc(z, d, "#ffcf74", int(t * 30) + 1)
        for e in self.foes:
            if e.windup:
                arc(e.pos, e.facing, "#ff754c", 4)
            x, y = xy(e.pos)
            if -100 < y < 1000:
                enemy_sprite(s, x, y, e, self.elapsed)
                if e.big:
                    label(e.pos - 1.42j, f"BIG DEMON   {e.hp} / 5", "#fff2c9")
        for p in self.alive():
            if p.immune > 0:
                pg.draw.circle(s, "#ffdd99", xy(p.pos), 32, 3)


def bone(s, x, y, a):
    dx, dy = round(math.cos(a) * 11), round(math.sin(a) * 11)
    for c, r in (("#443937", 6), ("#fff4d7", 4)):
        pg.draw.line(s, c, (x - dx, y - dy), (x + dx, y + dy), r + 1)
        for side in (-1, 1):
            for j in (-1, 1):
                pg.draw.circle(
                    s, c, (x + side * dx + j * dy // 4, y + side * dy - j * dx // 4), r
                )


def enemy_sprite(s, x, y, e, t):
    big = e.big
    k = 2 if big else 1
    dark = "#26262b"
    base = "#a0a1a1" if e.immune <= 0 else "#fff4d7"
    light = "#dadbd5"
    angle = t * 9 + x
    pg.draw.ellipse(s, "#504d42", (x - 23 * k, y + 10 * k, 46 * k, 14 * k))
    if e.kind == "Slime":
        jump = (
            math.sin(math.pi * min(1, abs(e.goal - e.pos))) if e.goal is not None else 0
        )
        y -= int(26 * jump)
        w = 26 - int(jump * 7)
        h = 34 + int(jump * 9) - int(4 * math.cos(t * 7))
        pg.draw.rect(s, dark, (x - w, y + 20 - h, w * 2, h), border_radius=13)
        pg.draw.rect(
            s, base, (x - w + 3, y + 22 - h, w * 2 - 6, h - 6), border_radius=12
        )
        pg.draw.circle(s, light, (x - 10, y + 30 - h), 5)
        y += 5
    elif e.kind == "Burrower":
        for i in range(3):
            pg.draw.ellipse(s, dark, (x - 25 + i * 5, y + 5 - i * 7, 50 - i * 10, 19))
            pg.draw.ellipse(s, base, (x - 22 + i * 5, y + 6 - i * 7, 44 - i * 10, 13))
        y += round(5 * math.sin(t * 14))
        pg.draw.polygon(s, light, [(x - 8, y - 6), (x, y - 28), (x + 8, y - 6)])
    elif e.kind == "Skeleton":
        for j in (-1, 1):
            bone(s, x + j * 9, y + 15, 1.4 + j * 0.35 * math.sin(angle))
        pg.draw.rect(s, dark, (x - 21, y - 25, 42, 37), border_radius=14)
        pg.draw.rect(s, base, (x - 18, y - 23, 36, 32), border_radius=12)
        for j in (-1, 0, 1):
            pg.draw.rect(s, light, (x + 6 * j - 2, y + 5, 4, 8))
        bone(s, x + 22, y - 15 if e.flash > 0 else y + 10, 1.1)
    else:

        def poly(color, pts):
            pg.draw.polygon(s, color, [(x + a * k, y + b * k) for a, b in pts])

        for j in (-1, 1):
            pg.draw.circle(
                s,
                dark,
                (x + j * 12 * k, y + int((14 + 3 * j * math.sin(angle)) * k)),
                9 * k,
            )
            reach = 37 if big else 28
            poly(dark, [(j * 6, -15), (j * 23, -reach), (j * 22, -7), (j * 12, 2)])
            poly(light, [(j * 11, -14), (j * 22, 5 - reach), (j * 18, -9)])
        pg.draw.circle(s, dark, (x, y), 23 * k)
        pg.draw.circle(s, base, (x, y), 20 * k)
        pg.draw.ellipse(
            s, dark, (x - 11 * k, y + 4 * k, 22 * k, (14 if e.flash > 0 else 8) * k)
        )
        for j in (-1, 1):
            poly(light, [(j * 9, 4), (j * 4, 4), (j * 7, 12)])
            poly(dark, [(j * 2, -6), (j * 18, -15), (j * 14, -7), (j * 3, -2)])
        if big:
            a = x + (45 if e.facing.real >= 0 else -45)
            b = y - (62 if e.windup else 22)
            pg.draw.line(s, "#422f21", (a, y + 30), (a, b), 9)
            pg.draw.polygon(
                s,
                dark,
                [(a - 17, b - 12), (a + 24, b - 20), (a + 24, b + 20), (a - 17, b + 9)],
            )
            pg.draw.polygon(
                s,
                light,
                [
                    (a + 12, b - 13),
                    (a + 22, b - 16),
                    (a + 22, b + 16),
                    (a + 12, b + 10),
                ],
            )
    for sign in (-1, 1):
        pg.draw.circle(s, dark, (x + sign * 8 * k, y - 3 * k), 5 * k)
        pg.draw.circle(
            s, "#ff5036" if big else "#ffd68c", (x + sign * 8 * k, y - 3 * k), 3 * k
        )
