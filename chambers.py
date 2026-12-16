"""Generate connected room groups from the entrance to the final door."""

from dataclasses import dataclass, field, replace
import math
import random

import pygame as pg
import forge
import vault
import ritual
import advanced
import encounters
import trials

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
    key_count: int = 1
    seal_at: float | None = None
    hall: bool = False
    layout: str = "Arena"
    profile: str = "Arena"
    ritual_start: float | None = None
    rewarded: bool = False
    rules: trials.Rules = field(default_factory=trials.Rules)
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


def offscreen(run, pos, margin=1):
    return not (run.left - .5 - margin <= pos.real <= run.left + 20.5 + margin
                and run.top - .5 - margin <= pos.imag <= run.top + run.view - .5 + margin)


def deploy(room, enemy, active, blocked, players, others=(), run=None):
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
            if run and not offscreen(run, pos, 1.5 if big else 1):
                return False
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
        e.key = spec.keys
        room.rules.adjust(e)
        batch.append(e)
        room.pending.pop(0)
        slots -= 1
    room.delay = 3.0
    return batch


def populate(room, enemy, number, boss, defeated=(), level=0, previous=()):
    room.round_number, room.level = number, level
    rules = room.rules
    room.budget = math.ceil(encounters.threat(number, level) * rules.scale)
    if rules.kind == "Golden":
        room.budget = math.ceil(room.budget * 1.25)
    room.cap = 30 if room.bounds.h >= 30 else 12
    room.style = random.choice(encounters.STYLES)
    if (
        defeated
        and rules.kind == "Standard"
        and not boss
        and room.layer > 0
        and room.bounds.w == 21
        and random.random() < 0.25
    ):
        room.style = "Rematch"
    if boss:
        kind = encounters.milestone(number)
        fixed = {5: "Red", 10: "Orange", 15: "Yellow", 20: "Blue", 25: "Purple", 30: "Abyss"}
        if number in fixed:
            rarity = fixed[number]
        else:
            for rarity in reversed(encounters.TIERS):
                if encounters.Spawn(kind, rarity).cost <= encounters.threat(number, level):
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
    if rules.kind == "Elite":
        room.style = "Elites"
    if rules.kind == "Survival":
        room.style = "Waves"
    room.pending = encounters.plan(
        room.budget - room.reserve, number, room.style,
        defeated if rules.kind == "Standard" and not boss else (), level, previous,
        limit=2 if boss else 3,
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
    rules.prepare(room)
    # Account for the full schedule before sorting it into deployment batches.
    room.budget += rules.swarm_cost + sum(spec.cost for spec in rules.extra)
    room.budget += sum(spec.cost for wave in rules.waves for spec in wave)
    schedule(room)
    starts = (
        [complex(x, room.bounds.bottom - 3) for x in (6, 8, 10, 12)]
        if room.number == 1
        else []
    )
    room.guards.extend(deploy(room, enemy, room.guards, room.boxes, starts))


def schedule(room):
    """Sort the full roster before splitting out the reinforcement wave."""
    batches = [room.pending, room.rules.extra, *room.rules.waves]
    roster = sorted((s for batch in batches for s in batch), key=lambda spec: spec.cost)
    # A shared boss counts as one carrier. The most expensive queued enemies
    # keep their keys through deployment, even when held for later waves.
    remaining = room.key_count
    if room.guards:
        room.guards[0].key = 1 if roster else remaining
        remaining -= room.guards[0].key
    for i in range(remaining):
        index = -1 - i % len(roster)
        spec = roster[index]
        roster[index] = replace(spec, keys=spec.keys+1)
    start = 0
    for batch in batches:
        end = start + len(batch)
        batch[:] = roster[start:end]
        start = end


def shape(room):
    l, t, w, h = room.bounds
    mid = l + w // 2
    room.layout = layout = random.choice((
        "Cloister", "Gallery", "Nest", "Spokes", "Orchard",
        "Crown", "Crossroads", "Labyrinth", "Sanctum",
    ))
    if layout in ("Crown", "Crossroads", "Labyrinth", "Sanctum"):
        room.boxes.clear()
        for z in room.floor:
            x, y = abs(z.real-mid), z.imag-room.bounds.centery
            if abs(y) > 7 or x >= w//2:
                continue
            if layout == "Crown":
                cover = 29 <= x*x+y*y <= 42 and min(x, abs(y)) > 1
            elif layout == "Crossroads":
                cover = 3 <= x <= 6 and 3 <= abs(y) <= 6
            elif layout == "Labyrinth":
                cover = y in (-6, -2, 2, 6) and abs(z.real-mid-5*(-1)**((y+6)//4)) > 1
            else:
                cover = x in (4, 5) and abs(y) in (2, 3, 6, 7)
            if cover:
                room.boxes.add(z)
        return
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


def contour(room):
    """Cut the footprint down to a stepped silhouette before carving entrances."""
    center = complex(*room.bounds.center)
    profile = random.choice(("Diamond", "Oval", "Cross", "Hourglass", "Terraces"))
    room.profile = profile
    flip = random.choice((-1, 1))
    for z in room.floor.copy():
        x, y = abs((z-center).real), (z-center).imag * flip
        if profile == "Diamond":
            keep = x + abs(y) <= 13
        elif profile == "Oval":
            keep = (x/10)**2 + (y/9)**2 <= 1
        elif profile == "Cross":
            keep = min(x, abs(y)) <= 4
        elif profile == "Hourglass":
            keep = x <= 4 + abs(y) * .75 and abs(y) <= 9
        else:
            keep = x <= 4 + (y+10)//5*2 and abs(y) <= 9
        if not keep:
            room.floor.remove(z)


def carve(room):
    """Tunnel inward from each door, keeping clear of the secret's upper-left wall."""
    center = complex(*room.bounds.center)
    lanes = {center}
    if room.number == 1:
        lanes.update(center+i+8j for i in range(-4, 3))
        lanes.update(center+j*1j for j in range(11))
    for z in room.thresholds:
        x, y = int((z-center).real), int((z-center).imag)
        half = room.bounds.h // 2
        if abs(y) == half:
            # Turn across the rim before entering the room.
            rim = half-1 if y > 0 else 1-half
            lanes.update(center+i+rim*1j for i in range(min(0,x), max(0,x)+1))
            lanes.update(center+i*1j for i in range(min(0,rim), max(0,rim)+1))
            lanes.add(z)
        else:
            lanes.update(center+i+y*1j for i in range(min(0,x), max(0,x)+1))
            lanes.update(center+i*1j for i in range(0, y+1))
    # Opposite landing sites keep even a 2x2 reinforcement outside a
    # centered 15-tile viewport. Leave the secret wall on the left intact.
    mid = room.bounds.centerx
    for edge, sign in ((room.bounds.top, 1), (room.bounds.bottom-1, -1)):
        lanes.update(complex(x, edge+sign*j) for j in (0,1) for x in range(mid,mid+6))
        lanes.update(complex(mid, y) for y in range(min(edge,room.bounds.centery),
                                                   max(edge,room.bounds.centery)+1))
    room.floor.update(lanes)
    room.boxes.difference_update(lanes)
    # Trimming around pillars can leave isolated pockets. Never deploy into them.
    queue = [center]
    seen = {center}
    for z in queue:
        for d in (1, -1, 1j, -1j):
            if z+d in room.floor and z+d not in seen:
                queue.append(z+d)
                seen.add(z+d)
    room.floor = seen
    room.boxes.intersection_update(seen)
    room.lamps = [z for z in room.lamps if z not in lanes and
                  any(z+d in seen for d in (1, -1, 1j, -1j))]


def corridor(room):
    room.hall = True
    room.layout = "Hall"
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
    def layout(self, ids):
        """A short central route with short, independent side branches."""
        depth = random.randint(4, 9)
        self.shortest = depth
        turn = random.randint(0, min(2, depth-3))
        rows = depth-turn
        # Rooms on the same row share a height so side doors stay aligned.
        tall = random.sample(range(1, rows), max(1, rows//2))
        heights = [33 if y in tall else 21 for y in range(rows+1)]
        tops = [1 + sum(h+1 for h in heights[y+1:]) for y in range(rows+1)]
        self.height = tops[0] + heights[0]
        cells = {}
        ids.append(1)

        def place(x, y):
            num = ids.pop()
            cells[x, y] = num
            bounds = pg.Rect(22*x, tops[y], 21, heights[y])
            self.rooms[num] = Room(num, y, bounds)
            return x, y

        def connect(a, b):
            rect = self.rooms[cells[a]].bounds
            dx, dy = b[0]-a[0], b[1]-a[1]
            if dx:
                x = rect.right if dx > 0 else rect.left-1
                y = rect.bottom-random.randint(3, 5)
                tiles = [complex(x, y), complex(x, y+1)]
            else:
                x = rect.left + random.choice((4, 10, 16))
                tiles = [complex(x+j, rect.top-1) for j in (-1, 0, 1)]
            self.doors.append(Door(tiles, (cells[a], cells[b]), set(), True, complex(dx, -dy)))

        spine = [place(0, y) for y in range(rows+1)]
        bearing = random.choice((-1, 1))
        spine.extend(place(bearing*x, rows) for x in range(1, turn+1))
        for a, b in zip(spine, spine[1:]):
            connect(a, b)
        self.last = cells[spine[-1]]
        # Each horizontal ray belongs to one junction. Never connect adjacent rays.
        slots = [(y, side) for y in range(rows) for side in (-1, 1)]
        extra = len(ids)
        minimum = max(2, math.ceil(extra / 4))
        # Reserve two spine junctions with exactly one side door apiece.
        forks = random.sample(range(rows), 2)
        for y in forks:
            self.rooms[cells[spine[y]]].key_count = 2
        slots = [(y, side) for y, side in slots if y not in forks]
        count = random.randint(minimum, min(len(slots)+2, extra, minimum+2))
        self.ends = set()
        junctions = [(y, random.choice((-1, 1))) for y in forks]
        junctions.extend(random.sample(slots, count-2))
        for y, side in junctions:
            count -= 1
            length = random.randint(max(1, len(ids)-4*count), min(4, len(ids)-count))
            previous = spine[y]
            for x in range(1, length+1):
                # A tip can turn north if it cannot block a later branch.
                bend = (x == length and x > 1 and (y+1, side) not in junctions
                        and (previous[0], y+1) not in cells and random.random() < .5)
                node = place(previous[0], y+1) if bend else place(side*x, y)
                connect(previous, node)
                previous = node
            self.ends.add(cells[previous])
        for room in self.rooms.values():
            make_room(room, room.number == self.last and self.run.round % 5 == 0)

    def secrets(self, enemy):
        candidates = [i for i, room in self.rooms.items() if not room.hall and i != self.last]
        selected = []
        for index in range(random.randint(1, 3)):
            ends = [i for i in candidates if i in self.ends]
            merchant = index == 0
            pool = ends if ends and (merchant or random.random() < .8) else candidates
            num = random.choice(pool)
            candidates.remove(num)
            selected.append(vault.Vault(self, enemy, num, merchant))
        return selected

    def __init__(self, r, enemy, count=None, branch=None, start_hall=None):
        self.run = r
        self.keys = 0
        self.order = []
        self.rooms = {}
        self.doors = []
        self.lapiz = set()
        self.ruby = set()
        self.ice = set()
        self.bars = set()
        self.bursts = []
        self.sealed = None
        self.pairs = {}
        self.ends = set()
        n = count or random.randint(12, 20)
        ids = list(range(2, n + 1))
        random.shuffle(ids)
        if n >= 12:
            self.layout(ids)
            left, prior, split = self.rooms[self.last].bounds.left, {self.last}, False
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
                prior.update(ids)
        self.left = min(room.bounds.left for room in self.rooms.values())
        self.right = max(room.bounds.right for room in self.rooms.values())
        for room in self.rooms.values():
            if room.number == self.last and r.round % 5 == 0:
                continue
            if (
                room.layer > 0
                and room.bounds.h == 21
                and room.key_count == 1
                # A corridor auto-opens its next room, bypassing the red door.
                and not (r.round % 5 == 0 and any(
                    d.targets == (room.number, self.last) for d in self.doors
                ))
                and room.number != self.last
                and room.number not in self.ends
                and room.bounds.w == 21
                and not any(other.hall for other in self.rooms.values())
                and random.random() < 0.45
            ):
                corridor(room)
            else:
                shape(room)
                if self.ends and room.bounds.h == 21:
                    contour(room)
        if self.ends:
            trials.configure(self)
        self.vaults = self.secrets(enemy) if self.ends else [vault.Vault(self, enemy, merchant=True)]
        self.vault = self.vaults[0]
        self.secret_tiles = set().union(*(v.inside for v in self.vaults))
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
            if room.hall:
                # Side entrances meet the open lower aisle below the shrine.
                for z in room.thresholds:
                    if z.real in (room.bounds.left, room.bounds.right-1) and z.imag > room.bounds.centery:
                        room.floor.update(complex(z.real, y) for y in range(int(z.imag), room.bounds.bottom))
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
        # Leave a clear altar before pairing crates or placing guards.
        for room in self.rooms.values():
            if not room.hall:
                center = complex(*room.bounds.center)
                altar = {center+x+y*1j for x in (-1, 0, 1) for y in (-1, 0, 1)}
                room.floor.update(altar)
                room.boxes.difference_update(altar)
                if self.ends:
                    carve(room)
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
        used = any(room.hall for room in self.rooms.values())
        if used:
            available = ()
        for secret in self.vaults:
            if used:
                secret.mimic = False
            elif getattr(secret, "mimic", False):
                used = True
                available = ()
        self.tiles = {z: room for room in self.rooms.values() for z in room.floor}
        self.enemy = enemy
        previous = set()
        for room in self.rooms.values():
            if not room.hall:
                populate(
                    room,
                    enemy,
                    r.round,
                    room.number == self.last and r.round % 5 == 0,
                    available,
                    r.g.level, previous,
                )
                previous = {e.kind for e in room.guards + room.pending}
                if any(e.kind in encounters.BOSSES for e in room.guards + room.pending):
                    available = ()
        self.chests = {}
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
        if any(e.boss for e in room.guards):
            room.seal_at = r.elapsed + 12
        if r.round == 1 and num == self.vault.room:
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
                and (num in d.targets if d.side else room.bounds.collidepoint(
                    d.center.real - d.direction.real, d.center.imag - d.direction.imag
                ))
                and self.exposed(d)
                and self.pending(d)
                and d.requires.issubset(self.order)
            ]
            if options:
                self.open_room(self.pending(random.choice(options))[0])
            elif num != 1:
                # A terminal hall has no guard to drop a replacement key.
                self.keys += 1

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
            room.pending.sort(key=lambda spec: spec.cost)
            blocked = r.g.crates | set(r.g.bombs) | set(r.g.fire) | set(self.chests)
            batch = deploy(
                room,
                self.enemy,
                active,
                blocked,
                [p.pos for p in living],
                [e for e in r.foes if e.room != num], run=r,
            )
            if batch:
                r.foes.extend(batch)
                r.hint, r.hint_time = "Reinforcements!", 1.5
            else:
                room.delay = .25
                if not active and r.hint_time <= 0:
                    r.hint, r.hint_time = "Move to draw out the next wave", 1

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

    def cleared(self, num):
        room = self.rooms[num]
        return not (room.pending or room.reserve or room.rules.waiting()
                    or any(e.room == num and e.hp > 0 for e in self.run.foes))

    def blocked_by_foes(self, door):
        if door is self.exit:
            return any(not self.cleared(num) for num in self.order)
        return any(not self.cleared(i) for i in door.targets if self.rooms[i].opened) or any(
            not self.cleared(i) for i in door.requires if self.rooms[i].opened)

    def ready(self, door):
        return self.keys > 0 and door.requires.issubset(self.order) and not self.blocked_by_foes(door)

    def spawn_chest(self, room):
        z = complex(*room.bounds.center)
        self.chests[z] = room.number
        _, lapiz, ruby = room.rules.odds
        roll = random.random()*100
        if roll < ruby:
            self.ruby.add(z)
        elif roll < ruby + lapiz:
            self.lapiz.add(z)
        self.run.g.sound("forge")

    def rewards(self):
        r = self.run
        occupied = {e.room for e in r.foes if e.hp > 0}
        for num in self.order:
            room = self.rooms[num]
            if room.hall or room.rewarded:
                continue
            if room.pending or room.reserve or room.rules.waiting() or num in occupied:
                room.ritual_start = None
                continue
            if room.ritual_start is None:
                room.ritual_start = r.elapsed
            elif r.elapsed - room.ritual_start >= 1.5:
                self.spawn_chest(room)
                room.rewarded = True
                room.ritual_start = None

    def process(self, living):
        r = self.run
        for secret in self.vaults:
            secret.tick(living, r.delta)
            if r.g.mode == "Shop":
                return
        vault.collect(r, living)
        if any(v.state == "fight" for v in self.vaults):
            return
        for num in self.order:
            shrine = self.rooms[num].shrine
            if shrine and shrine.tick(r, living):
                return
        trials.tick(self, living)
        self.reinforce(living)
        self.rewards()
        if r.locked or self.sealed:
            return
        for z, num in list(self.chests.items()):
            if self.rooms[num].opened and any(abs(p.pos - z) < 0.85 for p in living):
                del self.chests[z]
                rules = self.rooms[num].rules
                vault.toss(r, z, ruby=z in self.ruby, lapiz=z in self.lapiz,
                           bonus=rules.loot, golden=rules.kind == "Golden")
                self.ruby.discard(z)
                self.lapiz.discard(z)
        for door in self.doors:
            if not self.exposed(door) or not any(door.near(p) for p in living):
                continue
            pending = self.pending(door)
            if not pending and door.targets:
                continue
            if self.blocked_by_foes(door):
                if r.hint_time <= 0:
                    r.hint, r.hint_time = "Defeat all enemies", .6
                return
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
                r.hint_time = 0
                r.g.sound("forge")
                return
            if not all(abs(p.pos - door.center) < 3.6 for p in living):
                r.hint = "Gather at the exit"
                r.hint_time = 0.5
                return
            self.keys -= 1
            r.g.sound(940)
            if r.round <= forge.LAST_BLESSING or r.round % 5 == 0:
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
            elif room.ritual_start is not None:
                consecrate(s, *xy(complex(*room.bounds.center)), r.elapsed-room.ritual_start)
            elif room.shrine:
                room.shrine.paint(s, xy, r.elapsed, font)
        for z, num in self.chests.items():
            if not self.rooms[num].opened:
                continue
            x, y = xy(z)
            if z in self.ruby:
                vault.chest(s, x, y, True)
                continue
            if z in self.lapiz:
                pg.draw.rect(s, "#14367b", (x-29, y-24, 58, 48), border_radius=6)
                pg.draw.rect(s, "#367deb", (x-26, y-21, 52, 18), border_radius=5)
                pg.draw.rect(s, "#88e9ff", (x-29, y-24, 58, 48), 3, border_radius=6)
                pg.draw.line(s, GOLD, (x-27, y), (x+27, y), 4)
                pg.draw.polygon(s, "#ccfbff", [(x,y-13),(x+10,y),(x,y+13),(x-10,y)])
                im = font(22).render("LAPIZ", True, "#9feaff")
                s.blit(im, im.get_rect(center=(x,y-38)))
                continue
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
            boss_door = pending and any(e.boss for e in self.rooms[pending[0]].guards)
            col = "#9c876b" if self.ready(door) else "#514739"
            if boss_door:
                col = "#ff5049"
            for z in door.tiles:
                x, y = xy(z)
                pg.draw.rect(s, "#191521", (x - 30, y - 30, 60, 60))
                pg.draw.rect(s, col, (x - 29, y - 29, 58, 58), 3)
                for dx in (-18, -6, 6, 18):
                    pg.draw.line(s, "#de303c" if boss_door else "#7e5744", (x + dx, y - 23), (x + dx, y + 23), 8)
            x, y = xy(door.center)
            if not self.ready(door):
                pg.draw.rect(s, "#362d28", (x - 13, y - 17, 26, 30), 5, border_radius=9)
                pg.draw.rect(s, "#aa9470", (x - 16, y - 5, 32, 22), border_radius=4)
                pg.draw.circle(s, "#272120", (x, y + 4), 5)
                pg.draw.line(s, "#272120", (x, y + 4), (x, y + 12), 4)
                y += 41
            if pending:
                continue
            im = font(23).render("EXIT", True, "#d4bd96")
            pg.draw.rect(
                s,
                "#181623",
                im.get_rect(center=(x, y)).inflate(16, 12),
                border_radius=5,
            )
            s.blit(im, im.get_rect(center=(x, y)))
        for secret in self.vaults:
            if secret.state != "absent" and self.rooms[secret.room].opened:
                secret.paint(s, xy, font)
        vault.paint_rewards(self.run, s, xy, font)
        for e in r.foes:
            if getattr(e, "key", False):
                x, y = xy(e.pos - (2.1j if e.big else 1.08j))
                for i in range(e.key):
                    key_icon(s, x + 24*i - 12*(e.key-1), y)
        for z, item in r.visible_loot():
            if item == "Key":
                key_icon(s, *xy(z))
            elif item == ritual.CRUCIFIX:
                x, y = xy(z)
                ritual.crucifix(s, x, y + round(4 * math.sin(4 * r.elapsed)))
                label = font(23).render(item, True, "#ffce71", "#211922")
                s.blit(label, label.get_rect(center=(x, y - 41)))


def consecrate(s, x, y, age):
    """Two counter-rotating seals and sparks converging on the altar."""
    t = min(1, age / 1.5)
    radius = round(24 + 44 * math.sin(t * math.pi / 2))
    pg.draw.circle(s, "#483549", (x, y), radius)
    for size, color, speed in [(radius, GOLD, 1), (radius-7, "#fff4d5", -1)]:
        pg.draw.circle(s, color, (x, y), size, 2)
        points = [(x+size*math.cos(a), y+size*math.sin(a))
                  for a in (speed*t+i*math.pi/3 for i in range(6))]
        for i in (0, 1):
            pg.draw.polygon(s, color, points[i::2], 2)
    for i in range(32):
        phase = (i*.618 + t*1.6) % 1
        a = i*2.4 + t*2
        d = (1-phase)*radius
        px, py = round(x+d*math.cos(a)), round(y+d*math.sin(a)-phase*46)
        pg.draw.circle(s, "#fff5bf" if i%2 else GOLD, (px, py), 1+i%3)
    pg.draw.line(s, "#fff7da", (x, y-20), (x, y+20), 4)
    pg.draw.line(s, GOLD, (x-12, y-6), (x+12, y-6), 4)


def key_icon(s, x, y):
    for color, width in (("#211922", 11), (GOLD, 6)):
        pg.draw.line(s, color, (x - 4, y), (x + 18, y), width)
        pg.draw.line(s, color, (x + 14, y), (x + 14, y + 8), width)
        pg.draw.circle(s, color, (x - 9, y), 11, width)


def tracking_targets(run):
    """Track active bosses and the last few living opponents in each open fight."""
    by_room = {}
    for e in run.foes:
        if e.hp > 0 and not getattr(e, "retired", False):
            by_room.setdefault(e.room, []).append(e)
    for group in by_room.values():
        for e in group:
            boss = e.boss or e.kind == ritual.KIND
            if boss and (e.awake or run.locked == e.room or run.dimension):
                yield e, True
            elif len(group) <= 3:
                yield e, False


def reveal_stragglers(run):
    """Once exposed in the final three, keep hunting even if another wave arrives."""
    for e, boss in tracking_targets(run):
        if boss or e.kind not in ("Mimicling", "Burrower") or e.pursuing:
            continue
        e.pursuing = e.revealed = True
        e.rally = e.goal = None
        e.wait = 0
        if e.cast == "Dig":
            e.cast = ""
            e.timer = 0


def pointers(run, arena, screen):
    # Anchor to the nearest corner and point from that corner to the target.
    w, h = arena.get_size()
    used = {}
    for enemy, boss in sorted(tracking_targets(run), key=lambda pair: not pair[1]):
        dest = pg.Vector2(screen(enemy.pos))
        if not boss and 0 <= dest.x < w and 0 <= dest.y < h:
            continue
        right, bottom = dest.x > w / 2, dest.y > h / 2
        corner = right, bottom
        slot = used.get(corner, 0)
        used[corner] = slot + 1
        inset = 24 + 36 * slot
        origin = pg.Vector2(w-inset if right else inset, h-26 if bottom else 26)
        ray = dest-origin
        if ray.length_squared() < 1:
            ray = pg.Vector2(0, -1)
        ray = ray.normalize()
        cross = pg.Vector2(-ray.y, ray.x)
        color = "#ff4858" if boss else "#ffdd71"
        pg.draw.circle(arena, "#21151f", origin, 18)
        if boss:
            pg.draw.circle(arena, "#ffe4c2", origin, 18, 2)
        pg.draw.polygon(arena, color, [origin+ray*14, origin-ray*10+cross*10,
                                       origin-ray*5, origin-ray*10-cross*10])
