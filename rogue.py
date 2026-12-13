"""The ascent. Coordinates are in world squares, with north at decreasing y."""

import math
import random
from collections import Counter
from dataclasses import dataclass
import pygame as pg

HEIGHT = 21
GATES = (12,)
DIR = (1, -1, 1j, -1j)
LOOT = {"Coin": "#f6c859", "Blood": "#d34d48", "Bone": "#f7ecdb", "Artifact": "#b997ff"}
HP = {"Demon": 1, "Slime": 1, "Skeleton": 2, "Big Demon": 5}


XP = {"Slime": 6, "Demon": 10, "Skeleton": 16, "Big Demon": 45}
CLASSES = ("Miner", "Alchemist")
SPECIALS = {
    "Miner": [
        ("Pierce", "Cross one extra crate per rank", 2, {"Coin": 5, "Bone": 1}),
        ("Overcharge", "Double damage to enemies", 1, {"Blood": 3, "Coin": 8}),
    ],
    "Alchemist": [
        ("Starburst", "Add four diagonal blast arms", 1, {"Coin": 6, "Blood": 1}),
        ("Distill", "Restore one extra HP each round", 1, {"Bone": 2, "Coin": 6}),
    ],
}
CORE = [
    ("Blast size", "+25% of base reach", 8, {"Point": 1}),
    ("Capacity", "+1 active bomb", 4, {"Point": 1}),
    ("Speed", "+10% movement speed", 5, {"Point": 1}),
    ("Blast guard", "Ignore all bomb damage", 1, {"Point": 3}),
]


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
    replan: float = 0
    stride: float = 0

    def __post_init__(self):
        self.hp = HP[self.kind]

    @property
    def big(self):
        return self.kind == "Big Demon"


class Ascent:
    def __init__(self, g):
        self.g = g
        self.round = 0
        self.bag = Counter()
        self.ranks = Counter()
        self.level = 1
        self.xp = 0
        self.offers = CORE + SPECIALS[CLASSES[g.job]]
        self.next_round()

    @property
    def threshold(self):
        return 20 + 5 * (self.level - 1)

    def gain(self, e):
        amount = XP[e.kind]
        self.xp += amount
        self.popups.append((e.pos, amount, 1.0))
        self.hint = f"+{amount} XP"
        self.hint_time = 1.3
        while self.xp >= self.threshold:
            self.xp -= self.threshold
            self.level += 1
            self.bag["Point"] += 1
            self.hint = f"Level {self.level}   +1 point"
            self.g.sound(1050)

    def buy(self, i):
        name, desc, cap, cost = self.offers[i]
        if self.ranks[name] >= cap:
            self.message = "Already at maximum"
        elif any(self.bag[k] < v for k, v in cost.items()):
            self.message = "Not enough resources"
        else:
            self.bag.subtract(cost)
            self.ranks[name] += 1
            self.message = name + " upgraded"
            self.g.sound(1050)
            return True
        self.g.sound(180)
        return False

    def next_round(self):
        g = self.g
        self.round += 1
        g.mode = "Playing"
        g.bombs.clear()
        g.items.clear()
        g.fire.clear()
        g.time = 90
        g.landscape = None
        self.top = HEIGHT - 15
        self.cracked = set()
        self.loot = []
        self.shots = []
        self.effects = []
        self.foes = []
        self.popups = []
        self.elapsed = 0
        self.hint = ""
        self.hint_time = 0
        g.players = g.players[: len(g.seats)]
        for i, p in enumerate(g.players):
            p.pos = complex([10, 8, 12, 6][i], 18)
            p.hp = (
                min(5, getattr(p, "hp", 5) + 1 + self.ranks["Distill"])
                if p.alive
                else 3
            )
            p.alive = True
            p.stride = 0
            p.capacity = 1 + self.ranks["Capacity"]
            p.radius = 1 + 0.25 * self.ranks["Blast size"]
            p.speed = 0.16 / (1 + 0.1 * self.ranks["Speed"])
            p.immune = 0
        g.floor = {complex(x, y) for y in range(HEIGHT) for x in range(21)}
        g.crates = set()
        # Continuous cross-walls require a breach. Leave wide approach lanes.
        for y in GATES:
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
        for x in (2, 5, 15, 18):
            g.crates.add(complex(x, 15))
        self.foes = [Enemy("Slime", 3 + 14j), Enemy("Demon", 16 + 6j)]
        if self.round >= 2:
            self.foes.append(Enemy("Skeleton", 4 + 6j))
        if self.round >= 3:
            self.foes.append(Enemy("Demon", 17 + 16j))
        if self.round % 5 == 0:
            self.foes.append(Enemy("Big Demon", 9.5 + 5.5j))
        for x in range(min(5, (self.round - 1) // 5)):
            self.foes.append(
                Enemy(
                    random.choice(["Slime", "Demon", "Skeleton"]), complex(3 + x * 3, 3)
                )
            )
        self.hint = (
            "Defeat the Big Demon"
            if self.round % 5 == 0
            else f"Round {self.round}  /  {CLASSES[g.job]}"
        )
        self.hint_time = 2

    def clear(self, z):
        return z in self.g.floor and z not in self.g.crates

    def blast(self, z, r):
        # Quarter-square samples extend the visible tips and damage area together.
        cells = {z}
        directions = DIR + (
            (1 + 1j, 1 - 1j, -1 + 1j, -1 - 1j) if self.ranks["Starburst"] else ()
        )
        for d in directions:
            left = self.ranks["Pierce"]
            for j in range(1, math.ceil(r) + 1):
                m = z + d * j
                if m not in self.g.floor:
                    break
                if j > r:
                    cells.add(z + d * r)
                    break
                cells.add(m)
                if m in self.g.crates:
                    if not left:
                        break
                    left -= 1
        return cells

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

    def fits(self, e, z):
        half = 0.895 if e.big else 0.3
        for x in range(
            math.floor(z.real - half + 0.5), math.floor(z.real + half + 0.5) + 1
        ):
            for y in range(
                math.floor(z.imag - half + 0.5), math.floor(z.imag + half + 0.5) + 1
            ):
                m = complex(x, y)
                if m not in self.g.floor or (not e.big and m in self.g.crates):
                    return False
        return True

    def visible(self, e, a, b):
        n = max(1, math.ceil(abs(b - a) * 10))
        return all(self.fits(e, a + (b - a) * j / n) for j in range(1, n + 1))

    def route(self, e, target):
        # Path nodes guide steering. Only slimes finish each grid step.
        leap = e.kind == "Slime"
        if not leap and self.visible(e, e.pos, target):
            return target
        offset = 0.5 + 0.5j if e.big else 0
        start = cell(e.pos - offset) + offset
        queue = [start]
        parent = {start: None}
        best = start
        for z in queue:
            if abs(z - target) < abs(best - target):
                best = z
            if abs(best - target) < 0.72:
                break
            for d in DIR:
                m = z + d
                if m not in parent and self.fits(e, m):
                    parent[m] = z
                    queue.append(m)
        if best == start:
            return None
        while parent[best] is not None:
            if leap:
                if parent[best] == start:
                    return best
            elif self.visible(e, e.pos, best):
                return best
            best = parent[best]
        return start if abs(start - e.pos) > 0.01 else None

    def summon(self, boss):
        # Flood from the caller so every reinforcement can physically reach it.
        q = [cell(boss.pos)]
        seen = set(q)
        count = 0
        for z in q:
            if (z.imag < self.top - 1.6 or z.imag > self.top + 15.6) and self.clear(z):
                self.foes.append(Enemy("Demon", z, rally=boss))
                count += 1
                if count == 2:
                    break
            for d in DIR:
                if z + d not in seen and self.clear(z + d):
                    seen.add(z + d)
                    q.append(z + d)
        if count == 0:
            # At the summit, enter over the north edge if the last gate is sealed.
            for z in [m for m in q if m.imag == 0 and self.clear(m)][:2]:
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
        if (
            e.big
            and not any(p.pos.imag < 12 for p in living)
            and all(
                complex(x, 12) not in self.g.floor or complex(x, 12) in self.g.crates
                for x in range(21)
            )
        ):
            return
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
        e.replan -= dt
        if e.kind != "Slime" and e.replan <= 0 and e.pos.imag >= 0:
            e.goal = None
            e.replan = 0.15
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
                and all(not self.clear(e.goal + s * d * 1j) for s in (-1, 1))
                and random.random() < 0.45
            ):
                e.goal = None
                e.wait = 0.48
                e.flash = 0.32
                return
            e.facing = unit(d)
        speed = {
            "Demon": 1.55,
            "Skeleton": 1.15,
            "Slime": 2.7,
            "Big Demon": 1.08,
        }[e.kind]
        step = speed * dt * (0.85, 1, 1.15)[self.g.level]
        e.stride += min(step, abs(e.goal - e.pos)) * 5
        if abs(e.goal - e.pos) <= step:
            e.pos = e.goal
            e.goal = None
            if e.kind == "Slime":
                e.wait = random.uniform(0.25, 0.65)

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
        self.popups = [(z, n, t - dt) for z, n, t in self.popups if t > dt]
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
            if not self.ranks["Blast guard"] and any(
                abs(p.pos - z) < 0.66 or abs(old - z) < 0.66 for z in g.fire
            ):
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
                e.hp -= 1 + self.ranks["Overcharge"]
                e.immune = 0.45
                if e.hp <= 0:
                    self.foes.remove(e)
                    self.gain(e)
                    loot = {
                        "Skeleton": "Bone",
                        "Demon": "Blood",
                        "Big Demon": "Blood",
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
                    self.bag["Coin"] += 5
                    self.bag["Point"] += 1
        if not living:
            g.mode = "Finished"
            g.result = "Run over"
            g.sound(145)
        elif all(p.pos.imag < 1.5 for p in living):
            if any(e.big for e in self.foes):
                self.hint = "Defeat the Big Demon"
                self.hint_time = 0.4
            else:
                g.mode = "Shop" if self.round % 5 == 0 else "Clear"
                self.message = "Choose a team upgrade"
                g.choice = 0
                g.sound(940)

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
                label(
                    x + 0.5j,
                    "LOCKED" if any(e.big for e in self.foes) else "EXIT",
                    "#fff3b7",
                )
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
        for z, n, t in self.popups:
            label(z - (1.4 - t) * 1j, f"+{n} XP", "#fff3ba")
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
    angle = e.stride + 0.35 * math.sin(t * 4)
    pg.draw.ellipse(s, "#504d42", (x - 23 * k, y + 10 * k, 46 * k, 14 * k))
    if e.kind != "Slime":
        y -= round(3 * k * abs(math.sin(angle)))
        if e.flash > 0:
            x += round(9 * e.facing.real)
            y += round(9 * e.facing.imag)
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
            b = y - (round(22 + 48 * math.sin(2 * e.windup)) if e.windup else 22)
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


def row(i):
    return pg.Rect(173, 180 + 65 * i, 934, 54)


def workshop(g, text, box):
    run = g.run
    gold = "#edc078"
    cream = "#eee0bf"
    text(f"ROUND {run.round}   /   WORKSHOP", 640, 51, 50, gold)
    text(
        f"{CLASSES[g.job]}   •   Level {run.level}   •   {run.xp} / {run.threshold} XP",
        640,
        97,
        29,
        cream,
    )
    text(
        "      ".join(
            f"{key}  {run.bag[key]}"
            for key in ["Point", "Coin", "Blood", "Bone", "Artifact"]
        ),
        640,
        142,
        26,
        gold,
    )
    for i, (name, desc, limit, cost) in enumerate(run.offers):
        a = row(i)
        active = i == g.choice
        color = "#241e17" if active else cream
        box(gold if active else "#494033", *a, 8)
        text(name, a.x + 111, a.centery, 28, color)
        text(desc, a.x + 393, a.centery, 23, color)
        text(f"{run.ranks[name]} / {limit}", a.x + 610, a.centery, 24, color)
        price = " + ".join(f"{v} {k}{'s' if v > 1 else ''}" for k, v in cost.items())
        text(
            "MAX" if run.ranks[name] >= limit else price,
            a.x + 790,
            a.centery,
            23,
            color,
        )
    a = row(len(run.offers))
    active = g.choice == len(run.offers)
    box(gold if active else "#394d40", *a, 9)
    text(
        f"Continue to round {run.round + 1}",
        640,
        a.centery,
        29,
        "#241e17" if active else cream,
    )
    text(run.message, 640, 654, 26, gold)
    text(
        "Up / Down to choose     A / Enter to confirm     Start to continue",
        640,
        690,
        22,
        cream,
    )
