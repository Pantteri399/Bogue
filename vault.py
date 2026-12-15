"""Hidden rooms, chest loot and the silver volley encounter."""

import math
import random
import pygame as pg
import forge
from tactics import cell
import encounters


def chest_multiplier(threat, round_number):
    return 1 + len(str(threat)) // 2 + int(round_number % 5 == 0)


def toss(run, z, ruby=False, *, lapiz=False, bonus=1, golden=False):
    player = min((p for p in run.g.players if p.alive), key=lambda p: abs(p.pos-z))
    b = player.build
    ranks = b.ranks
    digits = len(str(run.threat))
    multiplier = chest_multiplier(run.threat, run.round)
    # Coin range, budget and material chances for each tier.
    low, high, budget, artifact, blood, bone = (
        (20, 25, 24, 12, 25, 60) if ruby else
        (12, 17, 15, 7, 17, 42) if lapiz else
        (5, 10, 6, 3, 10, 25)
    )
    budget += digits * ranks["Threat scavenging"]
    rewards = {"Coin": random.randint(low, high)}
    rolls = [
        ("Artifact", artifact + ranks["Relic sense"], 6),
        ("Blood", blood + 2 * ranks["Bloodhound"], 4),
        ("Bone", bone + 5 * ranks["Scavenger"], 3),
    ]
    for item, chance, cost in rolls:
        if budget >= cost and random.randrange(100) < chance:
            count = random.randint(1, 2) if ruby and item == "Bone" else 1
            rewards[item] = min(count, budget // cost)
            budget -= cost * rewards[item]
    # Spend spare budget on core rewards, never on rare shop upgrades.
    pool = [name for name, _, cap, _ in forge.CHEST_UPGRADES if ranks[name] < cap]
    random.shuffle(pool)
    for name in pool[:budget // 6]:
        rewards[name] = 1
    summary = []
    for name, count in rewards.items():
        amount = encounters.loot_count(count * multiplier, run.g.level)
        if name == "Coin":
            amount = b.credit_coins(amount * bonus * (2 if golden else 1))
        elif any(o[0] == name for o in forge.CHEST_UPGRADES):
            ranks[name] += 1
            amount = 1
        else:
            amount = b.credit_loot(name, amount * bonus)
            if name == "Artifact":
                b.bag["Coin"] += math.ceil(amount * ranks["Prospector"])
        # Share the actual payout once, retaining fractional materials.
        if name in ("Coin", "Artifact", "Blood", "Bone"):
            for ally in run.builds:
                if ally is not b:
                    ally.bag[name] += amount / 4
        summary.append(f"+{amount:g} {name}")
    # Independent bonus, one whole point regardless of loot multipliers.
    point_chance = 30 if ruby else 20 if lapiz else 10
    if random.randrange(100) < point_chance:
        b.credit_loot("Point", 1)
        summary.append("+1 Point")
    previous = b.maxhp
    b.apply(player)
    player.hp = min(b.maxhp, player.hp + b.maxhp - previous)
    run.relics.append((z, z, "  ".join(summary), run.elapsed, ruby))
    run.g.sound("forge")


def collect(run, living):
    run.relics[:] = [drop for drop in run.relics if run.elapsed - drop[3] < 2.5]


class Vault:
    def __init__(self, m, enemy, host_room=None, merchant=False):
        self.r = m.run
        self.enemy = enemy
        self.state = "absent"
        self.shots = []
        self.boss = None
        self.inside = set()
        self.revealed = False
        self.trial = []
        # Keep the original relative weights when a secret is guaranteed.
        roll = random.random() * (.4 if host_room is not None else 1)
        self.kind = (
            "Vault"
            if roll < 0.15
            else (
                random.choice(("Treasury", "Shrine", "Cache", "Archive", "Trial"))
                if roll < 0.4
                else "None"
            )
        )
        if merchant or (host_room is None and self.r.round == 1):
            self.kind = "Merchant"
            self.revealed = True
        if self.kind == "None":
            return
        self.state = "hidden"
        self.host = m
        self.room = host_room or (m.last if self.r.round == 1 else 1)
        room = m.rooms[self.room]
        left = room.bounds.left
        y = room.bounds.top + 6
        self.center = complex(left + 3, y)
        self.door = complex(left + 7, y)
        self.box = pg.Rect(left, y - 3, 8, 8)
        self.inside = {complex(left + x, h) for x in range(1, 7) for h in range(y - 2, y + 4)}
        for x in range(8):
            for h in range(y - 3, y + 5):
                room.floor.discard(complex(left + x, h))
        room.lamps = [
            z for z in room.lamps if not self.box.collidepoint(z.real, z.imag)
        ]
        for h in range(y - 3, y + 5):
            room.floor.add(complex(left + 8, h))
        for h in (y - 4, y + 5):
            room.floor.update(complex(left + x, h) for x in range(9))
        if host_room is not None:
            # Join the cracked brick to the altar without exposing the chamber.
            approach = {self.door+step for step in (1, 2, 3)}
            approach.update(self.door+3+j*1j for j in range(1, 5))
            room.floor.update(approach)
            room.boxes.difference_update(approach)
        room.boxes.intersection_update(room.floor)
        self.mimic = (
            self.kind == "Vault" and random.random() < (0.2, 0.35, 0.5, 0.5)[self.r.g.level]
        )

    def breach(self, z):
        if self.state != "hidden" or z != self.door or not self.host.rooms[self.room].opened:
            return
        self.state = "open"
        g = self.r.g
        g.floor.update(self.inside | {self.door})
        g.landscape = None
        self.r.torches.extend([self.center - 2 - 2j, self.center + 3 + 3j])
        self.r.hint = "Secret opened!"
        self.r.hint_time = 2
        g.sound("forge")

    def options(self):
        return {
            "Treasury": ("10 coins", "3 bones"),
            "Shrine": ("Heal 2", "-1 HP / 12 coins"),
            "Cache": ("Heal + supplies",),
            "Archive": ("Amber relic",),
            "Trial": ("15s trial outside",),
        }.get(self.kind, ())

    def secret(self, living, dt):
        r = self.r
        if self.state == "trial":
            self.time -= dt
            self.trial = [e for e in self.trial if e.hp > 0]
            r.hint, r.hint_time = (
                f"Trial  {len(self.trial)} left / {math.ceil(self.time)}s",
                0.3,
            )
            if not self.trial or self.time <= 0:
                if not self.trial:
                    self.owner.credit_coins(15)
                    r.hint = "Trial won! +15 coins"
                else:
                    r.hint = "Trial expired"
                self.state = "empty"
                r.hint_time = 2
            return
        if self.state != "open":
            return
        if self.kind == "Merchant":
            count = sum(cell(p.pos) in self.inside for p in living)
            if count and count == len(living):
                self.state = "empty"
                r.g.mode = "Shop"
                r.g.choice = 0
                for build in r.builds:
                    forge.begin(build, r.round, merchant=True)
                r.g.sound("forge")
            elif count:
                r.hint = f"Gather at the merchant  {count}/{len(living)}"
                r.hint_time = 0.5
            return
        for p in living:
            for i, label in enumerate(self.options()):
                if abs(p.pos - (self.center + (2 * i - len(self.options()) + 1) * 1j)) > 0.8:
                    continue
                b = p.build
                if self.kind == "Trial":
                    # Trial guards stay outside. They never hold a door key.
                    room = r.map.rooms[self.room]
                    active = sum(e.room == self.room for e in r.foes)
                    sites = list(
                        room.floor
                        - r.g.crates
                        - room.thresholds
                        - set(r.g.bombs)
                        - set(r.g.fire)
                    )
                    random.shuffle(sites)
                    for z in sites:
                        if len(self.trial) >= min(3, room.cap - active):
                            break
                        if (
                            all(abs(z - e.pos) > e.radius + 0.3 for e in r.foes)
                            and all(3 < abs(z - p.pos) for p in living)
                            and abs(z - self.door) < 6
                        ):
                            e = self.enemy("Demon", z, room=self.room)
                            e.reborn = True
                            self.trial.append(e)
                            r.foes.append(e)
                    if self.trial:
                        self.state, self.owner, self.time = "trial", b, 15
                    else:
                        r.hint, r.hint_time = "Clear space outside", 1
                    return
                if self.kind == "Shrine" and i:
                    if p.hp <= 1:
                        r.hint, r.hint_time = "Need more than 1 HP", 1
                        return
                    p.hp -= 1
                    b.credit_coins(12)
                elif self.kind == "Treasury":
                    if i:
                        b.credit_loot("Bone", 3)
                    else:
                        b.credit_coins(10)
                elif self.kind == "Archive":
                    b.ranks["Amber"] += 1
                    b.apply(p)
                    p.hp += 0.5
                else:
                    p.hp = min(b.maxhp, p.hp + 2)
                    if self.kind == "Cache":
                        b.credit_loot("Bone", 2)
                        b.credit_loot("Blood", 2)
                self.state = "empty"
                r.hint, r.hint_time = label, 2
                r.g.sound("forge")
                return

    def tick(self, living, dt):
        if self.kind != "Vault":
            self.secret(living, dt)
            return
        r = self.r
        if self.state in ("open", "ruby"):
            for p in living:
                if abs(p.pos - self.center) > 0.86:
                    continue
                if self.state == "open" and self.mimic:
                    if sum(e.room == self.room for e in r.foes) >= self.host.rooms[self.room].cap:
                        return
                    self.state = "fight"
                    r.g.floor.discard(self.door)
                    r.g.landscape = None
                    self.boss = self.enemy(
                        "Mimic", self.center - 1j, room=self.room, cooldown=1.1, flash=0.4
                    )
                    r.foes.append(self.boss)
                    for i, q in enumerate(living):
                        q.pos = self.center + complex(i - 1, 2)
                        q.immune = 1
                    r.shake = 0.55
                    r.g.sound("roar")
                    r.hint = "Mimic! Door sealed"
                    r.hint_time = 2
                else:
                    ruby = self.state == "ruby"
                    toss(r, self.center, ruby)
                    self.state = "empty"
                break
        if self.state != "fight":
            return
        if self.boss.hp <= 0:
            self.state = "ruby"
            r.g.floor.add(self.door)
            r.g.landscape = None
            self.shots.clear()
            r.hint = "Ruby chest unlocked"
            r.hint_time = 2
            return
        shots = []
        for z, v in self.shots:
            z += v * dt
            if complex(round(z.real), round(z.imag)) not in self.inside:
                continue
            for p in living:
                if abs(z - p.pos) < 0.43:
                    r.hurt(p)
                    break
            else:
                shots.append((z, v))
        self.shots = shots

    def attack(self, e, diff, dt):
        if e.cooldown > 0.46:
            e.facing = diff / (abs(diff) or 1)
            step = e.pos + e.facing * dt * 1.1
            if (
                abs(diff) > 1.65
                and self.r.fits(e, step)
                and all(
                    f is e or abs(f.pos - step) >= f.radius + e.radius
                    for f in self.r.foes
                )
            ):
                e.pos = step
                e.stride += dt * 8
        if e.cooldown <= 0:
            for a in (-0.55, -0.27, 0, 0.27, 0.55):
                self.shots.append(
                    (e.pos, e.facing * 4.1 * complex(math.cos(a), math.sin(a)))
                )
            e.cooldown = 1.85
            self.r.g.sound("slash")

    def paint(self, s, xy, font):
        if self.state == "hidden":
            x, y = xy(self.door)
            pg.draw.circle(
                s,
                "#ffe281" if self.revealed else "#a78753",
                (x, y),
                22 if self.revealed else 10,
                4,
            )
            pg.draw.rect(s, "#716578", (x - 26, y - 25, 52, 21))
            pg.draw.lines(
                s,
                "#3e3645",
                False,
                [(x - 7, y - 28), (x + 3, y - 17), (x - 3, y - 9), (x + 5, y + 5)],
                4,
            )
        if self.state == "open" and self.kind == "Merchant":
            x, y = xy(self.center - 2)
            pg.draw.polygon(s, "#885593", [(x,y-32),(x-28,y+28),(x+28,y+28)])
            pg.draw.circle(s, "#281c32", (x,y-3), 15)
            for dx in (-6,6):
                pg.draw.circle(s, "#ffda79", (x+dx,y-4), 3)
            title = font(26).render("Merchant", True, "#ffe499", "#281c32")
            s.blit(title, title.get_rect(center=(x,y-48)))
        elif self.state == "open" and self.options():
            for i, label in enumerate(self.options()):
                x, y = xy(self.center + (2 * i - len(self.options()) + 1) * 1j)
                pg.draw.circle(s, "#dbad65", (x, y), 27, 4)
                im = font(22).render(label, True, "#fff4d9", "#211d26")
                s.blit(im, im.get_rect(center=(x, y)))
        elif self.state in ("open", "ruby"):
            x, y = xy(self.center)
            for dx, dy in [(-38, 6), (34, 21), (43, -9), (-26, 22)]:
                pg.draw.circle(s, "#f7bd4c", (x + dx, y + dy), 9)
            chest(s, x, y, self.state == "ruby")
        if self.state == "fight":
            x, y = xy(self.door)
            for dx in range(-24, 30, 12):
                pg.draw.line(s, "#b85c4a", (x + dx, y - 30), (x + dx, y + 30), 5)
        for z, v in self.shots:
            x, y = xy(z)
            pg.draw.circle(s, "#434852", (x, y), 11)
            pg.draw.circle(s, "#eef5ff", (x, y), 9)
            pg.draw.circle(s, "#8d9daf", (x, y), 6, 2)


def paint_rewards(run, s, xy, font):
    for a, b, name, start, ruby in run.relics:
        t = min(1, (run.elapsed - start) / 0.48)
        x, y = xy(a + (b - a) * t)
        y -= round(50 * math.sin(math.pi * t))
        color = "#ff6f94" if ruby else "#a5ebff"
        pg.draw.polygon(
            s, color, [(x, y - 18), (x + 13, y), (x, y + 18), (x - 13, y)]
        )
        label = font(32).render(name, True, color)
        rect = label.get_rect(center=(x, y - 32)).clamp(s.get_rect())
        if -20 < y < s.get_height() + 50:
            pg.draw.rect(s, "#211d26", rect.inflate(8, 4))
            s.blit(label, rect)


def chest(s, x, y, ruby=False):
    pg.draw.rect(s, "#2b1624", (x - 31, y - 27, 62, 54), border_radius=7)
    pg.draw.rect(
        s, "#bf284c" if ruby else "#965131", (x - 27, y - 22, 54, 44), border_radius=5
    )
    for dx in (-20, 20):
        pg.draw.line(s, "#ffd278", (x + dx, y - 22), (x + dx, y + 22), 5)
    pg.draw.line(s, "#f3bf63", (x - 27, y), (x + 27, y), 5)
    pg.draw.circle(s, "#ffd987", (x, y), 9)
    pg.draw.circle(s, "#ff376b" if ruby else "#55322a", (x, y), 6)


def sprite(s, x, y, e):
    if e.flash > 0:
        t = 1 - e.flash / 0.4
        y += round(60 * (1 - t))
        if t < 0.35:
            chest(s, x + round(5 * math.sin(33 * t)), y)
            return
        scale = round(140 * (0.45 + 0.55 * t))
        surface = pg.Surface((140, 140), pg.SRCALPHA)
        draw_body(surface, 70, 70, e)
        s.blit(
            pg.transform.scale(surface, (scale, scale)),
            (x - scale // 2, y - scale // 2),
        )
        return
    draw_body(s, x, y, e)


def draw_body(s, x, y, e):
    for side in (-1, 1):
        pg.draw.lines(
            s,
            "#976444",
            False,
            [(x + 32 * side, y), (x + 54 * side, y - 16), (x + 63 * side, y + 14)],
            11,
        )
        pg.draw.line(
            s,
            "#bd8452",
            (x + 22 * side, y + 20),
            (x + 29 * side, y + 45 + round(side * 7 * math.sin(e.stride))),
            13,
        )
    gap = 28 if e.cooldown < 0.46 else 13
    pg.draw.rect(s, "#271222", (x - 40, y - 35, 80, 70), border_radius=6)
    pg.draw.rect(s, "#ba6334", (x - 40, y - 19 - gap, 80, 20), border_radius=4)
    pg.draw.rect(s, "#b87336", (x - 40, y + 9, 80, 25))
    for j in range(-30, 36, 12):
        pg.draw.polygon(
            s,
            "#fff1c5",
            [(x + j - 5, y - gap), (x + j + 5, y - gap), (x + j, y + 12 - gap)],
        )
    for side in (-1, 1):
        pg.draw.circle(s, "#ff4242", (x + 17 * side, y - 10 - gap), 6)
    if gap == 28:
        pg.draw.line(
            s, "#edf4ff", (x, y), (x + 110 * e.facing.real, y + 110 * e.facing.imag), 3
        )
