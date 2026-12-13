"""Generate connected room groups from the entrance north to the final door."""

from dataclasses import dataclass, field
import math
import random

import pygame as pg
import forge

GOLD = "#ffcf62"
MINT = "#7ef4ca"


@dataclass
class Room:
    number: int
    layer: int
    bounds: pg.Rect
    floor: set = field(default_factory=set)
    boxes: set = field(default_factory=set)
    lamps: list = field(default_factory=list)
    guards: list = field(default_factory=list)
    opened: bool = False


@dataclass
class Door:
    tiles: list
    targets: tuple
    requires: set
    side: bool = False

    @property
    def center(self):
        return sum(self.tiles) / len(self.tiles)

    def near(self, p):
        return min(abs(z - p.pos) for z in self.tiles) < 1.36


def chest_count(roll):
    return 0 if roll < 0.4 else 1 if roll < 0.9 else 2


def make_room(room, enemy, boss):
    rect = room.bounds
    l, t, w, h = rect
    mid = l + w // 2
    room.floor = {complex(x, y) for x in range(l, l + w) for y in range(t, t + h)}
    # Keep clear cross aisles near doors and a continuous central digging lane.
    for y in range(t + 3, t + h - 3, 6):
        for x in (l + 1, l + w - 3):
            start = complex(x, y + random.randint(0, 1))
            room.floor.difference_update((start, start + 1, start + 1j, start + 1 + 1j))
            room.lamps.append(start + 1j)
        for x in range(l, l + w - 1, 4):
            if random.random() < 0.66:
                room.boxes.update(
                    complex(a, y + 2) for a in (x, x + 1) if abs(a - mid) > 1
                )
    walls = [t + h // 2] if h < 30 else [t + 10, t + 22]
    for y in walls:
        for x in range(l, l + w):
            for dy in (0, 1):
                z = complex(x, y + dy)
                if x in (l, l + w - 1) or (w > 10 and x in (5, 6, 14, 15)):
                    room.floor.discard(z)
                    if dy:
                        room.lamps.append(z)
                else:
                    room.boxes.add(z)
    room.boxes.intersection_update(room.floor)
    room.boxes = {
        z
        for z in room.boxes
        if z.imag in walls or z.imag - 1 in walls or abs(z.real - mid) > 1
    }
    room.lamps.extend([complex(l, t), complex(rect.right - 1, t)])
    if boss:
        guard = enemy("Big Demon", 9.5 + 4.5j)
        for x in range(8, 13):
            for y in range(3, 7):
                room.floor.add(complex(x, y))
                room.boxes.discard(complex(x, y))
    else:
        guard = enemy(
            random.choice(("Demon", "Skeleton", "Slime")), complex(mid, t + 2)
        )
    guard.key = True
    room.guards.append(guard)
    room.guards.append(
        enemy(random.choice(("Demon", "Slime")), complex(l + 1, t + h - 3))
    )
    if h >= 19:
        room.guards.append(enemy("Slime", complex(l + w - 2, t + 2)))
    for e in room.guards:
        room.floor.add(complex(round(e.pos.real), round(e.pos.imag)))
        room.boxes.discard(e.pos)


class Chambers:
    def __init__(self, r, enemy, count=None, branch=None):
        self.run = r
        self.keys = 0
        self.order = []
        self.rooms = {}
        self.doors = []
        self.chests = {}
        n = count or random.choices((1, 2, 3, 4), (1, 3, 4, 5))[0]
        split = n == 4 and (random.random() < 0.65 if branch is None else branch)
        rest = list(range(2, n + 1))
        random.shuffle(rest)
        groups = [[1], rest[:2], rest[2:]] if split else [[1]] + [[i] for i in rest]
        self.last = groups[-1][0]
        heights = [36] if n == 1 else [21] + [16] * (len(groups) - 2) + [19]
        self.height = sum(heights) + len(groups)
        bottom = self.height
        prior = set()
        for layer, (ids, h) in enumerate(zip(groups, heights)):
            top = bottom - h
            for index, num in enumerate(ids):
                left, width = (11 * index, 10) if len(ids) == 2 else (0, 21)
                room = Room(num, layer, pg.Rect(left, top, width, h))
                self.rooms[num] = room
                make_room(room, enemy, num == self.last and r.round % 5 == 0)
            if layer:
                previous = groups[layer - 1]
                for side in range(max(len(previous), len(ids))):
                    cx = (
                        4 + side * 12
                        if max(len(previous), len(ids)) == 2
                        else random.choice([4, 10, 16])
                    )
                    width = random.randint(2, 4)
                    tiles = [complex(cx - width // 2 + j, bottom) for j in range(width)]
                    self.doors.append(
                        Door(tiles, (ids[side % len(ids)],), prior.copy())
                    )
            if len(ids) == 2:
                self.doors.append(
                    Door(
                        [complex(10, top + j) for j in range(1, 4)],
                        tuple(ids),
                        prior.copy(),
                        True,
                    )
                )
            prior.update(ids)
            bottom = top - 1
        self.exit = Door([complex(x, 0) for x in range(9, 13)], (), prior)
        self.doors.append(self.exit)
        for room in self.rooms.values():
            for door in self.doors:
                for z in door.tiles:
                    for d in (1, -1, 1j, -1j):
                        m = z + d
                        if room.bounds.collidepoint(m.real, m.imag):
                            room.floor.add(m)
                            room.boxes.discard(m)
        sites = [
            (z, room.number)
            for room in self.rooms.values()
            for z in room.floor - room.boxes
            if room.bounds.top + 1 <= z.imag < room.bounds.bottom - 3
            and abs(z.real - room.bounds.centerx) > 1
            and all(abs(e.pos - z) > 1.5 for e in room.guards)
        ]
        self.chests = dict(random.sample(sites, chest_count(random.random())))
        r.g.floor = set()
        r.g.crates = set()
        r.torches = []
        self.open_room(1)

    def open_room(self, num):
        room = self.rooms[num]
        if room.opened:
            return
        room.opened = True
        self.order.append(num)
        r = self.run
        r.g.floor.update(room.floor)
        r.g.crates.update(room.boxes)
        r.torches.extend(room.lamps)
        r.foes.extend(room.guards)
        for door in self.doors:
            if door.targets and self.exposed(door) and not self.pending(door):
                r.g.floor.update(door.tiles)
        r.g.landscape = None

    def exposed(self, door):
        if door.side:
            return any(self.rooms[i].opened for i in door.targets)
        # Each branch has an independent approach to the upper threshold.
        return any(
            room.opened
            and room.bounds.collidepoint(door.center.real, door.center.imag + 1)
            for room in self.rooms.values()
        )

    def pending(self, door):
        return [i for i in door.targets if not self.rooms[i].opened]

    def ready(self, door):
        return self.keys > 0 and door.requires.issubset(self.order)

    def process(self, living):
        r = self.run
        for z, num in list(self.chests.items()):
            if self.rooms[num].opened and any(abs(p.pos - z) < 0.85 for p in living):
                del self.chests[z]
                item = random.choice(["Blood", "Bone", "Point"])
                r.bag[item] += 1
                r.bag["Coin"] += 4
                r.hint = f"+4 coins   +1 {item}"
                r.hint_time = 2
                r.g.sound("forge")
        for door in self.doors:
            if not self.exposed(door) or not any(door.near(p) for p in living):
                continue
            pending = self.pending(door)
            if not pending and door.targets:
                continue
            if not self.ready(door):
                r.hint = (
                    "Explore both wings"
                    if not door.requires.issubset(self.order)
                    else "Find the gold key"
                )
                r.hint_time = 0.5
                return
            if pending:
                self.keys -= 1
                self.open_room(pending[0])
                r.hint = f"Room {pending[0]} opened"
                r.hint_time = 1.5
                r.g.sound("forge")
                return
            if not all(abs(p.pos - door.center) < 3.6 for p in living):
                r.hint = "Gather at the exit"
                r.hint_time = 0.5
                return
            self.keys -= 1
            r.g.sound(940)
            if r.round % 5 == 0:
                r.g.mode = "Shop"
                r.g.choice = 0
                forge.roll(r)
            else:
                r.next_round()
            return

    def paint(self, s, xy, font):
        r = self.run
        for room in self.rooms.values():
            if not room.opened:
                x, y = xy(complex(*room.bounds.topleft))
                s.fill(
                    "#06070c", (x - 30, y - 30, room.bounds.w * 60, room.bounds.h * 60)
                )
        for z, num in self.chests.items():
            if not self.rooms[num].opened:
                continue
            x, y = xy(z)
            for w, h, dy, color in [
                (54, 45, 0, "#261420"),
                (48, 38, 0, "#c77d37"),
                (40, 28, 2, "#743e35"),
                (48, 5, 0, GOLD),
                (12, 14, 3, GOLD),
            ]:
                pg.draw.rect(
                    s, color, (x - w // 2, y - h // 2 + dy, w, h), border_radius=3
                )
            for dx in (-17, 17):
                pg.draw.line(s, GOLD, (x + dx, y - 18), (x + dx, y + 18), 4)
            pg.draw.circle(
                s, "#fff6b8", (x + 15, y - 24), int(4 + 2 * math.sin(5 * r.elapsed))
            )
        for door in self.doors:
            if not self.exposed(door):
                continue
            pending = self.pending(door)
            if door.targets and not pending:
                continue
            col = MINT if self.ready(door) else GOLD
            for z in door.tiles:
                x, y = xy(z)
                pg.draw.rect(s, "#191521", (x - 30, y - 30, 60, 60))
                pg.draw.rect(s, col, (x - 29, y - 29, 58, 58), 3)
                for dx in (-18, -6, 6, 18):
                    pg.draw.line(s, "#7e5744", (x + dx, y - 23), (x + dx, y + 23), 8)
            x, y = xy(door.center)
            msg = (
                "EXIT"
                if not pending
                else str(pending[0])
                if door.side
                else f"ROOM {pending[0]}"
            )
            im = font(24).render(msg, True, col)
            pg.draw.rect(
                s,
                "#181623",
                im.get_rect(center=(x, y)).inflate(16, 12),
                border_radius=5,
            )
            s.blit(im, im.get_rect(center=(x, y)))
        for e in r.foes:
            if getattr(e, "key", False):
                key_icon(s, *xy(e.pos - (1.85j if e.big else 0.78j)))
        for z, item in r.loot:
            if item == "Key":
                key_icon(s, *xy(z))


def key_icon(s, x, y):
    for color, width in (("#211922", 11), (GOLD, 6)):
        pg.draw.line(s, color, (x - 4, y), (x + 18, y), width)
        pg.draw.line(s, color, (x + 14, y), (x + 14, y + 8), width)
        pg.draw.circle(s, color, (x - 9, y), 11, width)
