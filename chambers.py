"""Generate connected room groups from the entrance to the final door."""

from dataclasses import dataclass, field
import math
import random

import pygame as pg
import forge
import vault
import ritual
import advanced
import encounters

GOLD = "#ffcf62"


@dataclass
class Room:
    number: int
    layer: int
    bounds: pg.Rect
    floor: set = field(default_factory=set)
    boxes: set = field(default_factory=set)
    lamps: list = field(default_factory=list)
    thresholds: set = field(default_factory=set)
    guards: list = field(default_factory=list)
    budget: int = 0
    cap: int = 0
    style: str = ""
    round_number: int = 1
    level: int = 0
    pending: list = field(default_factory=list)
    delay: float = 0
    reserve: int = 0
    add: str = "Demon"
    opened: bool = False
    hall: bool = False
    shrine: ritual.Shrine | None = None


@dataclass
class Door:
    tiles: list
    targets: tuple
    requires: set
    side: bool = False
    direction: complex = -1j

    @property
    def center(self):
        return sum(self.tiles) / len(self.tiles)

    def near(self, p):
        return min(abs(z - p.pos) for z in self.tiles) < 1.36


def chest_count(roll):
    return 0 if roll < 0.4 else 1 if roll < 0.9 else 2


def make_room(room, boss):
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
                if x in (l, l + w - 1) or (w > 10 and x - l in (5, 6, 14, 15)):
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
        for x in range(l + 8, l + 13):
            for y in range(3, 7):
                room.floor.add(complex(x, y))
                room.boxes.discard(complex(x, y))


def deploy(room, enemy, active, blocked, players, others=()):
    """Place one batch on free tiles, keeping unplaced purchases for a retry."""
    # Leave space for the next scripted summon until its reserve is spent.
    slots = room.cap - len(active) - min(2, room.reserve // encounters.BASE[room.add])
    if room.style == "Waves":
        slots = min(slots, 3)
    free = room.floor - blocked - room.thresholds
    sites = list(free)
    random.shuffle(sites)
    if room.style == "Ambush":
        sites.sort(key=lambda z: abs(z.real - room.bounds.centerx), reverse=True)
    batch = []
    while slots > 0 and room.pending:
        spec = room.pending[0]
        big = spec.kind == "Big Demon" or spec.kind in encounters.BOSSES

        def safe(z):
            if big and not all(z + d in free for d in (1, 1j, 1 + 1j)):
                return False
            pos = z + (0.5 + 0.5j if big else 0)
            return all(abs(pos - p) >= 3 for p in players) and all(
                abs(pos - e.pos) >= 1 + e.radius for e in [*active, *others, *batch]
            )

        site = next((z for z in sites if safe(z)), None)
        if site is None:
            break
        e = enemy(
            spec.kind,
            site + (0.5 + 0.5j if big else 0),
            rarity=spec.rarity,
            modifier=spec.modifier,
            room=room.number,
        )
        if e.echo:
            encounters.scale_boss(e, room.round_number, room.level)
        batch.append(e)
        room.pending.pop(0)
        slots -= 1
    room.delay = 3.0
    return batch


def populate(room, enemy, number, boss, defeated=(), level=0):
    room.round_number, room.level = number, level
    room.budget = encounters.threat(number, level)
    room.cap = min(12, max(5, room.bounds.w * room.bounds.h // 40))
    room.style = random.choice(encounters.STYLES)
    if (
        defeated
        and not boss
        and room.layer > 0
        and room.bounds.w == 21
        and random.random() < 0.25
    ):
        room.style = "Rematch"
    if boss:
        kind = encounters.milestone(number)
        rarity = "Gray"
        if number > encounters.BOSSES[kind][0]:
            for rarity in reversed(encounters.RARITIES):
                if encounters.Spawn(kind, rarity).cost <= room.budget:
                    break
        boss_unit = enemy(
            kind,
            room.bounds.left + 9.5 + 4.5j,
            room=room.number,
            boss=True,
            rarity=rarity,
        )
        room.guards.append(boss_unit)
        encounters.configure_boss(boss_unit, level)
        encounters.scale_boss(boss_unit, number, level)
        if kind == "Slime King":
            advanced.twins(room, boss_unit)
        room.add = {
            "Slime King": "Slime",
            "Bone Emperor": "Skeleton",
            "Dungeon Heart": "Shield Skeleton",
        }.get(kind, "Demon")
        count = 0 if number in (5, 20) else 4 if number >= 25 else 2
        room.reserve = count * encounters.BASE[room.add]
    room.pending = encounters.plan(
        room.budget - room.reserve, number, room.style, defeated, level
    )
    if room.style == "Rematch" and room.pending[0].kind in encounters.BOSSES:
        spec = room.pending.pop(0)
        rematch = enemy(
            spec.kind,
            complex(*room.bounds.center) - 4j,
            room=room.number,
            boss=True,
            rarity=spec.rarity,
            modifier=spec.modifier,
        )
        room.guards.append(rematch)
        encounters.configure_boss(rematch, level)
        encounters.scale_boss(rematch, number, level)
        if spec.kind == advanced.KING:
            advanced.twins(room, rematch)
        for e in room.guards:
            room.boxes.difference_update({z for z in room.boxes if abs(z - e.pos) < 2})
    starts = (
        [complex(x, room.bounds.bottom - 3) for x in (6, 8, 10, 12)]
        if room.number == 1
        else []
    )
    room.guards.extend(deploy(room, enemy, room.guards, room.boxes, starts))
    if room.guards:
        room.guards[0].key = True


def shape(room):
    l, t, w, h = room.bounds
    mid = l + w // 2
    layout = random.choice(("Cloister", "Gallery", "Nest", "Spokes", "Orchard"))
    if layout in ("Spokes", "Orchard"):
        for z in room.floor:
            x, y = abs(z.real - mid), abs(z.imag - room.bounds.centery)
            if x > 1 and 2 < z.imag - t < h - 4:
                if x == y if layout == "Spokes" else x % 3 == y % 3 == 0:
                    room.boxes.add(z)
        return
    if layout == "Gallery":
        room.lamps.extend(complex(mid + side * 2, t + 2) for side in (-1, 1))
    # Recessed walls retain one clear cross aisle at each threshold.
    for y in range(t + 3, t + h - 3, 3):
        for edge, sign in ((l, 1), (l + w - 1, -1)):
            depth = random.randint(0, max(1, w // (5 if layout == "Gallery" else 3)))
            removed = {
                complex(edge + sign * j, y + k) for j in range(depth) for k in range(3)
            }
            candidate = room.floor - removed
            q = [next(iter(candidate))]
            seen = set(q)
            for z in q:
                for d in (1, -1, 1j, -1j):
                    if z + d in candidate and z + d not in seen:
                        seen.add(z + d)
                        q.append(z + d)
            if seen == candidate:
                room.floor = candidate
    room.boxes.intersection_update(room.floor)
    for z in room.floor:
        if (
            t + 2 < z.imag < t + h - 4
            and abs(z.real - mid) > 1
            and random.random()
            < {"Gallery": 0.12, "Nest": 0.32, "Cloister": 0.21}[layout]
        ):
            room.boxes.add(z)


def corridor(room):
    room.hall = True
    l, t, w, h = room.bounds
    cy = t + h // 2
    # Solid partitions leave just one two-tile entrance on each side.
    room.floor = {
        complex(l + x, y)
        for x in range(w)
        for y in range(t, t + h)
        if y < t + 2
        or y >= t + h - 3
        or 9 <= x <= 11
        or (abs(y - cy) <= 4 and x not in (8, 12))
        or y in (cy, cy + 1)
    }
    room.boxes.clear()
    room.lamps = [complex(l + x, cy + dy) for x in (8, 12) for dy in (-2, 3)]
    room.shrine = ritual.Shrine(room, random.choice((-1, 1)))


def route(n):
    # A row can extend in either direction, but never back over itself.
    steps = []
    previous = -1j
    for _ in range(n - 1):
        previous = random.choice([d for d in (-1, -1j, 1) if d != -previous])
        steps.append(previous)
    return steps


class Chambers:
    def __init__(self, r, enemy, count=None, branch=None, start_hall=None):
        self.run = r
        self.keys = 0
        self.order = []
        self.rooms = {}
        self.doors = []
        self.chests = {}
        self.pairs = {}
        n = count or random.randint(12, 20)
        ids = list(range(2, n + 1))
        random.shuffle(ids)
        if n >= 12:
            # Insert a fork after distinct full rooms so every pair rejoins.
            forks = random.randint(2, (n - 1) // 3)
            singles = n - 2 * forks
            after = random.sample(range(singles - 1), forks)
            groups = [[1]]
            for i in range(singles - 1):
                if i in after:
                    groups.append([ids.pop(), ids.pop()])
                groups.append([ids.pop()])
            steps = route(len(groups))
            for i, group in enumerate(groups):
                if len(group) == 2:
                    steps[i - 1:i + 1] = [-1j, -1j]
            split = True
        else:
            split = n == 4 and (random.random() < 0.65 if branch is None else branch)
            groups = [[1], ids[:2], ids[2:]] if split else [[1]] + [[i] for i in ids]
            steps = [-1j, -1j] if split else route(n)
        self.last = groups[-1][0]
        h = 36 if n == 1 else 21
        self.height = (1 + steps.count(-1j)) * (h + 1)
        top = self.height - h
        left = 0
        prior = set()
        for layer, ids in enumerate(groups):
            if layer:
                direction = steps[layer - 1]
                previous = groups[layer - 1]
                if direction == -1j:
                    top -= h + 1
                    branches = max(len(previous), len(ids))
                    for side in range(branches):
                        cx = left + (
                            4 + side * 12
                            if branches == 2
                            else random.choice([4, 10, 16])
                        )
                        width = random.randint(2, 4)
                        tiles = [
                            complex(cx - width // 2 + j, top + h) for j in range(width)
                        ]
                        self.doors.append(
                            Door(tiles, (ids[side % len(ids)],), prior.copy())
                        )
                else:
                    x = left + (21 if direction == 1 else -1)
                    tiles = [complex(x, top + h - j) for j in (2, 3)]
                    self.doors.append(
                        Door(tiles, tuple(ids), prior.copy(), direction=direction)
                    )
                    left += direction * 22
            for index, num in enumerate(ids):
                width = 10 if len(ids) == 2 else 21
                room = Room(num, layer, pg.Rect(left + 11 * index, top, width, h))
                self.rooms[num] = room
                make_room(room, num == self.last and r.round % 5 == 0)
            if len(ids) == 2:
                self.doors.append(
                    Door(
                        [complex(left + 10, top + j) for j in range(1, 4)],
                        tuple(ids),
                        prior.copy(),
                        True,
                    )
                )
            if n < 12 or len(ids) == 1:
                prior.update(ids)
        self.left = min(room.bounds.left for room in self.rooms.values())
        self.right = max(room.bounds.right for room in self.rooms.values())
        for room in self.rooms.values():
            if room.number == self.last and r.round % 5 == 0:
                continue
            if (
                room.layer > 0
                and room.number != self.last
                and room.bounds.w == 21
                and not any(other.hall for other in self.rooms.values())
                and random.random() < 0.45
            ):
                corridor(room)
            else:
                shape(room)
        self.vault = vault.Vault(self, enemy)
        if (
            split
            and not any(room.hall for room in self.rooms.values())
            and encounters.VORGRIM in r.defeated
            and self.vault.state == "absent"
            and (random.random() < 0.30 if start_hall is None else start_hall)
        ):
            corridor(self.rooms[1])
        r.relics = []
        r.found = set()
        self.exit = Door([complex(left + x, 0) for x in range(9, 13)], (), prior)
        self.doors.append(self.exit)
        for room in self.rooms.values():
            for door in self.doors:
                for z in door.tiles:
                    for d in (1, -1, 1j, -1j):
                        m = z + d
                        if room.bounds.collidepoint(m.real, m.imag):
                            room.thresholds.add(m)
                            room.floor.add(m)
                            room.boxes.discard(m)
        spawn = self.rooms[1]
        for x in (6, 8, 10, 12):
            z = complex(x, self.height - 3)
            spawn.floor.add(z)
            spawn.boxes.discard(z)
        self.gate = complex(10, self.height)
        for offset in range(1, 4):
            tile = self.gate - offset * 1j
            spawn.floor.add(tile)
            spawn.boxes.discard(tile)
        # Pair existing adjacent cells without blocking any extra paths.
        for room in self.rooms.values():
            for z in sorted(room.boxes, key=lambda z: (z.imag, z.real)):
                if (
                    z not in self.pairs
                    and z + 1 in room.boxes
                    and random.random() < 0.55
                ):
                    self.pairs[z] = z + 1
                    self.pairs[z + 1] = z
        # A shrine, a mimic or a returning boss uses the round's mini-boss slot.
        available = r.defeated
        if any(room.hall for room in self.rooms.values()):
            self.vault.mimic = False
            available = ()
        elif getattr(self.vault, "mimic", False):
            available = ()
        self.enemy = enemy
        for room in self.rooms.values():
            if not room.hall:
                populate(
                    room,
                    enemy,
                    r.round,
                    room.number == self.last and r.round % 5 == 0,
                    available,
                    r.g.level,
                )
                if any(e.kind in encounters.BOSSES for e in room.guards + room.pending):
                    available = ()
        sites = [
            (z, room.number)
            for room in self.rooms.values()
            for z in room.floor - room.boxes
            if not room.hall
            and room.bounds.top + 1 <= z.imag < room.bounds.bottom - 3
            and abs(z.real - room.bounds.centerx) > 1
            and all(abs(e.pos - z) > 1.5 for e in room.guards)
        ]
        self.chests = dict(random.sample(sites, chest_count(random.random())))
        for room in self.rooms.values():
            if room.hall:
                self.chests[room.shrine.treasure] = room.number
        r.g.floor = set()
        r.g.crates = set()
        r.torches = []
        self.open_room(1)
        # Keep the foyer outside deployment floors, including later waves.
        r.g.floor.update(complex(x, self.height + y) for x in range(5, 16) for y in range(1, 6))
        r.g.floor.add(self.gate)
        r.g.crates.add(self.gate)
        self.height += 6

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
        if r.round == 1 and num == self.last:
            self.vault.breach(self.vault.door)
        for door in self.doors:
            if door.targets and self.exposed(door) and not self.pending(door):
                r.g.floor.update(door.tiles)
        r.g.landscape = None
        if room.hall:
            options = [
                d
                for d in self.doors
                if d.targets
                and room.bounds.collidepoint(d.center.real - d.direction.real, d.center.imag - d.direction.imag)
                and self.exposed(d)
                and self.pending(d)
                and d.requires.issubset(self.order)
            ]
            if options:
                self.open_room(random.choice(options).targets[0])

    def reinforce(self, living):
        r = self.run
        for num in self.order:
            room = self.rooms[num]
            if (r.locked and r.locked != num) or not room.pending:
                continue
            active = [e for e in r.foes if e.room == num]
            if len(active) >= room.cap - min(
                2, room.reserve // encounters.BASE[room.add]
            ):
                continue
            if room.delay > 1.5 >= room.delay - r.delta:
                r.hint, r.hint_time = "Incoming wave!", 1.5
            room.delay -= r.delta
            if room.delay > 0:
                continue
            blocked = r.g.crates | set(r.g.bombs) | set(r.g.fire) | set(self.chests)
            batch = deploy(
                room,
                self.enemy,
                active,
                blocked,
                [p.pos for p in living],
                [e for e in r.foes if e.room != num],
            )
            if batch:
                if not any(getattr(e, "key", False) for e in active):
                    batch[0].key = True
                r.foes.extend(batch)
                r.hint, r.hint_time = "Reinforcements!", 1.5

    def exposed(self, door):
        if door.side:
            return any(self.rooms[i].opened for i in door.targets)
        approach = door.center - door.direction
        return any(
            room.opened and room.bounds.collidepoint(approach.real, approach.imag)
            for room in self.rooms.values()
        )

    def pending(self, door):
        return [i for i in door.targets if not self.rooms[i].opened]

    def ready(self, door):
        return self.keys > 0 and door.requires.issubset(self.order)

    def process(self, living):
        r = self.run
        self.vault.tick(living, r.delta)
        if r.g.mode == "Shop":
            return
        vault.collect(r, living)
        if self.vault.state == "fight":
            return
        for num in self.order:
            shrine = self.rooms[num].shrine
            if shrine and shrine.tick(r, living):
                return
        self.reinforce(living)
        if r.locked:
            return
        for z, num in list(self.chests.items()):
            if self.rooms[num].opened and any(abs(p.pos - z) < 0.85 for p in living):
                del self.chests[z]
                vault.toss(r, z)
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
            if r.round <= 4 or r.round % 5 == 0:
                r.g.mode = "Shop"
                r.g.choice = 0
                for b in r.builds:
                    forge.begin(b, r.round)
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
            elif room.shrine:
                room.shrine.paint(s, xy, r.elapsed, font)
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
            col = "#9c876b" if self.ready(door) else "#514739"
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
                else str(pending[0]) if door.side else f"ROOM {pending[0]}"
            )
            if not self.ready(door):
                pg.draw.rect(s, "#362d28", (x - 13, y - 17, 26, 30), 5, border_radius=9)
                pg.draw.rect(s, "#aa9470", (x - 16, y - 5, 32, 22), border_radius=4)
                pg.draw.circle(s, "#272120", (x, y + 4), 5)
                pg.draw.line(s, "#272120", (x, y + 4), (x, y + 12), 4)
                if door.side:
                    continue
                y += 41
            im = font(23).render(msg, True, "#d4bd96")
            pg.draw.rect(
                s,
                "#181623",
                im.get_rect(center=(x, y)).inflate(16, 12),
                border_radius=5,
            )
            s.blit(im, im.get_rect(center=(x, y)))
        self.vault.paint(s, xy, font)
        for e in r.foes:
            if getattr(e, "key", False):
                key_icon(s, *xy(e.pos - (2.1j if e.big else 1.08j)))
        for z, item in r.visible_loot():
            if item == "Key":
                key_icon(s, *xy(z))
            elif item == ritual.CRUCIFIX:
                x, y = xy(z)
                ritual.crucifix(s, x, y + round(4 * math.sin(4 * r.elapsed)))
                label = font(23).render(item, True, "#ffce71", "#211922")
                s.blit(label, label.get_rect(center=(x, y - 41)))


def key_icon(s, x, y):
    for color, width in (("#211922", 11), (GOLD, 6)):
        pg.draw.line(s, color, (x - 4, y), (x + 18, y), width)
        pg.draw.line(s, color, (x + 14, y), (x + 14, y + 8), width)
        pg.draw.circle(s, color, (x - 9, y), 11, width)
