import os
import saves
import alchemy
import chambers
import attire, character
import forge, dungeon
import rogue, advanced, echo
import encounters
import trials
import math
import random
from array import array
from dataclasses import dataclass
from functools import lru_cache
import pygame as pg
from pygame._sdl2 import controller

from pathlib import Path

AUDIO = Path(__file__).resolve().parent / "audio"
LEVELS = ("Easy", "Normal", "Hard", "Expert")


def cell(z):
    return complex(math.floor(z.real + 0.5), math.floor(z.imag + 0.5))


def overlaps(z, block):
    d = z - block
    return abs(d.real) < 0.805 and abs(d.imag) < 0.805


DASH_KEYS = {pg.K_LALT: "WASD", pg.K_RALT: "Arrows"}
DASH_DURATION = 0.18
DIR = (1, -1, 1j, -1j)
COLORS = ["#66cbd4", "#ef8266", "#f8cf61", "#bca0ef"]
INK = "#25221c"
GOLD = "#e6bb74"
KEYS = {
    "WASD": (pg.K_d, pg.K_a, pg.K_s, pg.K_w),
    "Arrows": (pg.K_RIGHT, pg.K_LEFT, pg.K_DOWN, pg.K_UP),
}


@dataclass
class Player:
    pos: complex
    alive: bool = True
    radius: int = 1
    capacity: int = 1
    speed: float = 0.16
    wait: float = 0
    facing: complex = 0
    stride: float = 0
    goal: complex | None = None

    dash_max: int = 1
    dash_charges: int = 1
    dash_cooldown: float = 3
    dash_range: float = 2
    dash_recovery: float = 0
    dash_time: float = 0
    dash_direction: complex = 0

    @property
    def hp(self):
        return self._hp

    @hp.setter
    def hp(self, value):
        self._hp = math.ceil(round(value * 10, 9)) / 10

    def travel_distance(self, dt):
        return dt * 0.5 / self.speed


@lru_cache(None)
def tone(freq):
    if isinstance(freq, str):
        clip = pg.mixer.Sound(str(AUDIO / (freq + ".ogg")))
        clip.set_volume(0.43)
        return clip
    if freq in (110, 320, 1050):
        name = {110: "burst", 320: "drop", 1050: "pickup"}[freq]
        sound = pg.mixer.Sound(str(AUDIO / (name + ".ogg")))
        sound.set_volume(0.32 if freq == 110 else 0.22)
        return sound
    data = array(
        "h",
        (
            int(3500 * (1 - i / 6000) * math.sin(freq * i * 0.00014))
            for i in range(6000)
        ),
    )
    return pg.mixer.Sound(buffer=data)


W, H = 21, 15
SPAWNS = (0, complex(W - 1, H - 1), W - 1, (H - 1) * 1j)


def maze():
    # Carve a spanning tree between even coordinates, then add alternate paths.
    rooms = {complex(x, y) for x in range(0, W, 2) for y in range(0, H, 2)}
    stack = [random.choice(tuple(rooms))]
    floor = set(stack)
    while stack:
        z = stack[-1]
        options = [
            z + 2 * d for d in DIR if z + 2 * d in rooms and z + 2 * d not in floor
        ]
        if not options:
            stack.pop()
            continue
        m = random.choice(options)
        floor.update((m, (m + z) / 2))
        stack.append(m)
    for z in rooms:
        for d in (1, 1j):
            if z + 2 * d in rooms and random.random() < 0.54:
                floor.add(z + d)
        if sum(z + d in floor for d in DIR) < 2:
            floor.add(
                z
                + random.choice(
                    [d for d in DIR if z + 2 * d in rooms and z + d not in floor]
                )
            )
    # Equal clear starting lanes and a turn out of the first blast in either direction.
    safe = set()
    for z in SPAWNS:
        dx = 1 if z.real == 0 else -1
        dy = 1j if z.imag == 0 else -1j
        safe.update(
            z + a * dx + b * dy for a in range(3) for b in range(3) if (a, b) != (1, 1)
        )
    floor.update(safe)
    eligible = sorted(floor - safe, key=lambda z: (z.imag, z.real))
    crates = set(random.sample(eligible, round(0.75 * len(eligible))))
    return floor, crates


class Game:
    def __init__(self):
        self.choice = 0
        self.guide_return = "Menu"
        self.rogue = False
        self.rogue_menu = False
        self.checkpoint = None
        self.notice = ""
        self.run = None
        self.seats = []
        self.wins = [0] * 4
        self.mute = False
        self.level = 1
        self.board()
        self.mode = "Lobby"

    def sound(self, f):
        if not self.mute and pg.mixer.get_init():
            tone(f).play()

    def board(self):
        self.dash_requests = set()
        self.players = [Player(z) for z in SPAWNS]
        self.floor, self.crates = maze()
        self.landscape = None
        self.bombs = {}
        self.fire = {}
        self.items = {}
        self.time = 90
        self.result = ""

    def start(self):
        if self.mode == "Lobby" and not self.seats:
            self.sound(180)
            return
        if self.mode == "Playing":
            self.notice = ""
            self.mode = "Paused"
            self.choice = 0
        else:
            if self.mode == "Finished" or (self.mode == "Lobby" and self.rogue):
                self.board()
                if self.rogue:
                    self.run = rogue.Ascent(self, self.checkpoint)
                    self.checkpoint = None
            if self.mode != "Shop":
                self.mode = "Playing"
        self.sound(800)

    def action(self, device):
        if self.mode == "Lobby":
            if device in self.seats:
                self.seats.remove(device)
            elif len(self.seats) < 4:
                self.seats.append(device)
            self.sound(620)
        elif self.mode == "Playing" and device in self.seats:
            self.drop(self.seats.index(device))

    def drop(self, i):
        p = self.players[i]
        if self.run and (p.stunned or echo.enter(self.run, p)):
            return
        if self.run and p.alive and not self.run.dimension and trials.sacrifice(self.run.map, p):
            return
        active = sum(b[0] == i for b in self.bombs.values())
        if (
            p.alive
            and cell(p.pos) not in self.bombs
            and active < p.capacity
        ):
            fuse = 2.1
            if self.run:
                fuse -= 0.25 * p.build.ranks["Quick fuse"]
                fuse /= 1 + p.build.attack_bonus
                if p.build.tempo > 0:
                    fuse *= .5
                if p.build.holy_demolitionist:
                    fuse *= 1.3 if p.build.void else 1.2
            self.bombs[cell(p.pos)] = (i, self.time - fuse, p.radius)
            self.sound(320)

    def reach(self, z, r):
        if self.run:
            return self.run.blast(z, r)
        cells = {z}
        for d in DIR:
            for j in range(1, r + 1):
                m = z + j * d
                if m not in self.floor:
                    break
                cells.add(m)
                if m in self.crates:
                    break
        return cells

    def free(self, z):
        return z in self.floor and z not in self.crates and z not in self.bombs

    def bot(self, i):
        p = self.players[i]
        danger = set(self.fire)
        for z, (_, _, r) in self.bombs.items():
            danger.update(self.reach(z, r))
        targets = self.crates | {
            cell(q.pos) for q in self.players if q.alive and q is not p
        }
        escape = p.pos in danger
        if self.level == 0 and not escape and random.random() < 0.32:
            return random.choice(
                [0]
                + [d for d in DIR if self.free(p.pos + d) and p.pos + d not in danger]
            )
        # Breadth-first search keeps the first move on each candidate route.
        queue = [(p.pos, 0)]
        seen = {p.pos}
        for z, first in queue:
            if z not in danger:
                if escape or z in self.items:
                    return first
                if self.reach(z, p.radius) & targets:
                    if not first:
                        if self.level == 2:
                            # Only commit when a route out of the predicted blast exists.
                            unsafe = danger | self.reach(z, p.radius)
                            route = [z]
                            visited = {z}
                            for node in route:
                                if node not in unsafe:
                                    break
                                for d in DIR:
                                    dest = node + d
                                    if (
                                        dest not in visited
                                        and self.free(dest)
                                        and dest not in danger
                                    ):
                                        route.append(dest)
                                        visited.add(dest)
                            else:
                                return 0
                        self.drop(i)
                    return first
            for d in random.sample(DIR, 4):
                m = z + d
                if (
                    self.free(m)
                    and m not in seen
                    and m not in self.fire
                    and (escape or m not in danger)
                ):
                    queue.append((m, first or d))
                    seen.add(m)
        return 0

    def walk(self, p, delta):
        # Resolve one axis at a time for wall sliding.
        count = max(1, math.ceil(abs(delta) / 0.07))
        for _ in range(count):
            for step in (delta.real / count, 1j * delta.imag / count):
                if not step:
                    continue
                dest = p.pos + step
                if self.run and not self.run.fits_camera(p, dest):
                    continue
                center = cell(dest)
                blocked = False
                for off in (0, 1, -1, 1j, -1j, 1 + 1j, 1 - 1j, -1 + 1j, -1 - 1j):
                    z = center + off
                    if overlaps(dest, z) and (
                        z not in self.floor
                        or (self.run and not self.run.dimension and z in self.run.map.ice)
                        or z in self.crates
                    ):
                        blocked = True
                        break
                if not blocked:
                    p.pos = dest

    def move_player(self, i, direction, dt, speed=1):
        p = self.players[i]
        if p.dash_charges < p.dash_max:
            p.dash_recovery -= dt
            if p.dash_recovery <= 1e-9:
                p.dash_charges += 1
                if p.dash_charges < p.dash_max:
                    p.dash_recovery += p.dash_cooldown
                else:
                    p.dash_recovery = 0

        seat = self.seats[i]
        if self.run and p.stunned:
            self.dash_requests.discard(seat)
            p.dash_time = 0
            if direction:
                p.facing = direction / abs(direction)
            return
        if self.run and seat in self.dash_requests:
            self.dash_requests.remove(seat)
            if p.dash_charges and not p.dash_time:
                aim = direction or p.facing or 1
                p.dash_direction = aim / abs(aim)
                p.dash_time = DASH_DURATION
                if p.dash_charges == p.dash_max:
                    p.dash_recovery = p.dash_cooldown
                p.dash_charges -= 1
                forge.on_dash(self.run, p)

        if p.dash_time:
            step = min(dt, p.dash_time)
            distance = p.dash_range * (.65 if getattr(p, "gravity", False) else 1)
            self.walk(p, p.dash_direction * distance * step / DASH_DURATION)
            p.dash_time -= step
            dt -= step
        if dt > 0:
            self.walk(
                p, direction / max(1, abs(direction)) * p.travel_distance(dt) * speed
            )

    def drive_bot(self, i, p, dt):
        p.wait -= dt
        if p.wait > 0:
            return
        distance = p.travel_distance(dt)
        # Carry unused movement through turns so bots never lose time at tile centers.
        while distance > 1e-9:
            if p.goal is None:
                d = self.bot(i)
                if not d or not self.free(p.pos + d):
                    p.wait = (0.38, 0.16, 0.055)[self.level]
                    return
                p.goal = p.pos + d
            if p.goal in self.bombs and not overlaps(p.pos, p.goal):
                p.goal = cell(p.pos)
            delta = p.goal - p.pos
            if abs(delta) > distance:
                p.pos += delta * distance / abs(delta)
                return
            distance -= abs(delta)
            p.pos = p.goal
            p.goal = None

    def detonate(self, pending):
        while pending:
            z = pending.pop()
            if z not in self.bombs:
                continue
            self.sound(110)
            owner, _, radius = self.bombs.pop(z)
            duration = 0.38
            if self.run:
                build = self.run.builds[owner]
                duration += 0.15 * build.ranks["Afterglow"]
                cells = self.run.blast(z, radius, owner)
                if build.job == "Alchemist":
                    alchemy.spill(self.run, build, z, radius)
                self.run.explosions.append(rogue.Explosion(build, z, cells, self.time - duration))
            else:
                cells = self.reach(z, radius)
            for m in cells:
                self.fire[m] = max(duration, self.fire.get(m, 0))
                self.items.pop(m, None)
                if m in self.crates:
                    if self.run:
                        self.run.break_box(m, owner)
                        continue
                    self.crates.remove(m)
                    if random.random() < 0.45:
                        self.items[m] = random.choice(["+", "R", ">>"])
                if m in self.bombs:
                    pending.append(m)

    def tick(self, dt, moves):
        if self.mode != "Playing":
            return
        self.time -= dt
        self.fire = {z: v - dt for z, v in self.fire.items() if v > dt}
        if self.run:
            self.run.explosions = [x for x in self.run.explosions if self.time > x.expires]
        pending = [z for z, (_, due, _) in self.bombs.items() if self.time <= due]
        self.detonate(pending)
        if self.run:
            self.run.tick(dt, moves)
            return
        for i, p in enumerate(self.players):
            if not p.alive:
                continue
            old = p.pos
            if cell(old) not in self.fire:
                if i >= len(self.seats):
                    self.drive_bot(i, p, dt)
                else:
                    d = moves.get(self.seats[i], 0)
                    self.move_player(i, d, dt)
            travel = p.pos - old
            if travel:
                p.facing = travel / abs(travel)
                p.stride += abs(travel) * math.pi
            else:
                p.stride = 0
            if cell(old) in self.fire or cell(p.pos) in self.fire:
                p.alive = False
                continue
            item = self.items.pop(cell(p.pos), None)
            if item:
                self.sound(1050)
            if item == "+":
                p.capacity += 1
            if item == "R":
                p.radius += 1
            if item == ">>":
                p.speed = max(0.08, p.speed - 0.025)
        alive = [i for i, p in enumerate(self.players) if p.alive]
        humans_out = not any(i < len(self.seats) for i in alive)
        if humans_out or len(alive) < 2 or self.time <= 0:
            self.mode = "Finished"
            self.result = "Bots win!" if humans_out and alive else "Draw!"
            if len(alive) == 1:
                self.wins[alive[0]] += 1
                self.result = f"Player {alive[0] + 1} wins!"
            self.sound(940)


@lru_cache(None)
def font(size):
    return pg.font.Font(None, size)


GUIDE = forge.guide_pages()
GUIDE["Rooms"] = [
    ("Blood", "Wounded foes deal up to double damage.", "Combat", ""),
    ("Inferno", "Leave outlined tiles before the flames erupt.", "Fire", ""),
    ("Frozen", "Slide on ice. Blue blocks melt after 2.5 seconds.", "Ice", ""),
    ("Toxic", "Poison spreads from the marked tiles every 3 seconds.", "Poison", ""),
    ("Golden", "Fight 25% more threat for double chest coins.", "Reward", ""),
    ("Arena", "Doors seal until all waves are defeated.", "Sealed", ""),
    ("Graveyard", "Regular enemies rise once at half health.", "Revival", ""),
    ("Elite", "The room favors fewer, higher-rarity enemies.", "Rarity", ""),
    ("Survival", "Survive 30 seconds and defeat every wave.", "Sealed", ""),
    ("Sacrifice", "After looting, press Bomb at the altar to trade 1 HP.", "Extra chest", ""),
    ("Frenzy", "Enemies attack 25% faster.", "Modifier", ""),
    ("Armored", "Room enemies take 20% less damage from all sides.", "Modifier", ""),
    ("Explosive", "Leave the red circle when an enemy falls.", "Modifier", ""),
    ("Regeneration", "Enemies heal 1% of their maximum HP each second.", "Modifier", ""),
    ("Swarm", "50% more enemies with 30% less health.", "Modifier", ""),
    ("Gravity", "Dashes travel 35% less distance.", "Modifier", ""),
    ("Reinforcements", "More enemies join halfway through the fight.", "Modifier", ""),
]
GUIDE_COLUMNS = 10
TABS = [
    pg.Rect(26 + i % GUIDE_COLUMNS * 107, 99 + i // GUIDE_COLUMNS * 37, 102, 33)
    for i in range(len(GUIDE))
]
BACK = pg.Rect(897, 635, 196, 48)


def guide_vertical(page):
    column = page % GUIDE_COLUMNS
    below = column + GUIDE_COLUMNS
    return below if page == column and below < len(GUIDE) else column


def sections(title):
    if title in forge.CLASSES:
        count = len(forge.EXTRA[title]) - (len(forge.SCOUT_DASH) if title == "Scout" else 0)
        result = {f"Gear {i//6+1}": GUIDE[title][i:min(i+6,count)] for i in range(0,count,6)}
        result["Ability"] = [("Skill", forge.CLASSES[title], "Free", "-"), GUIDE[title][count],
                             ("Mastery", forge.MASTERY[title], "Blessing", "2")]
        if title == "Scout":
            result["Dash"] = GUIDE[title][6:9]
            result["Projectiles"] = GUIDE[title][9:]
        return result
    if title == "Rooms":
        return {"Rooms 1": GUIDE[title][:6], "Rooms 2": GUIDE[title][6:10],
                "Modifiers": GUIDE[title][10:]}
    if title in ("Loot", "Rarity"):
        return {f"{i+1} - {min(i+6,len(GUIDE[title]))}": GUIDE[title][i:i+6]
                for i in range(0,len(GUIDE[title]),6)}
    return {title: GUIDE[title]}


def shift_guide(g, direction):
    count = len(sections(list(GUIDE)[g.page]))
    if count > 1:
        g.subpage = (getattr(g, "subpage", 0) + direction) % count
    else:
        g.page = guide_vertical(g.page)
        g.subpage = 0


def guide_input(g, e):
    step = 0
    if e.type == pg.KEYDOWN:
        if e.key in (pg.K_ESCAPE, pg.K_BACKSPACE, pg.K_RETURN):
            g.mode = g.guide_return
        elif e.key in (pg.K_UP, pg.K_DOWN):
            shift_guide(g, 1 if e.key == pg.K_DOWN else -1)
        elif e.key in (pg.K_LEFT, pg.K_a):
            step = -1
        elif e.key in (pg.K_RIGHT, pg.K_d, pg.K_TAB, pg.K_SPACE):
            step = 1
    elif e.type == pg.CONTROLLERBUTTONDOWN:
        if e.button == 1:
            g.mode = g.guide_return
        elif e.button in (0, 10):
            step = 1
        elif e.button == 9:
            step = -1
    elif e.type == pg.MOUSEWHEEL:
        shift_guide(g, -e.y)
    elif e.type == pg.MOUSEBUTTONDOWN and e.button == 1:
        if BACK.collidepoint(e.pos):
            g.mode = g.guide_return
        for i in range(len(sections(list(GUIDE)[g.page]))):
            if pg.Rect(26+i*150, 171, 144, 29).collidepoint(e.pos):
                g.subpage = i
        for i, area in enumerate(TABS):
            if area.collidepoint(e.pos):
                step = i - g.page
    if step or g.mode != "Upgrades":
        g.subpage = 0
        g.page = (g.page + step) % len(GUIDE)
        g.sound(550)


def draw_guide(s, g, text):
    title = list(GUIDE)[g.page]
    text("FIELD GUIDE", 560, 31, 51, GOLD)
    note = {
        "Classes": "Round 2 / E, Right Ctrl or X. Engineers tap to overcharge and hold to build.",
        "Auras": "Multiply rarity and aura costs. One aura from round 6, two from 16. Champion rooms may start earlier.",
        "Rarity": "All multipliers apply to the gray base stats and drops.",
        "Bosses": "Thamiel drops a Sacred Crucifix. Holy Ascension adds +1 bomb and skill damage per threat digit. See class tabs.",
        "Scout": "Dash throws a stone. Crucifix grants a javelin with +35% range and +50% damage.",
        "Loot": "Chest loot gains +100% per pair of threat digits and another +100% every fifth round.",
        "Rooms": "Clear every wave to unlock doors. Gold arrows track the last three foes. Red arrows track bosses.",
        "Alchemist": "Pools last 4s. Skill heals allies for 4s. Bosses and champions resist the slow. Potency doubles base DPS.",
        "Engineer": "Hold 0.65s to build. Tap within 3 tiles (5 with Relay) to keep turrets powered while away.",
        "Classic": "Break crates to find pickups for this round.",
    }
    text(
        note.get(
            title,
            (
                "Earliest possible room rolls on Easy / Normal / Hard / Expert. Each room spends its threat differently."
                if title.startswith("Foes")
                else "Base prices shown. Each rank costs 1.25x the previous base, rounded up."
            ),
        ),
        560,
        73,
        23,
        "#dcc7a8",
    )
    for i, (name, area) in enumerate(zip(GUIDE, TABS)):
        active = i == g.page
        pg.draw.rect(s, GOLD if active else "#514433", area, border_radius=9)
        text(name, *area.center, 16, INK if active else "white")

    def row(y, values, color, size):
        for x, w, value in zip((38, 248, 816, 1018), (205, 555, 192, 75), values):
            fit = size
            while font(fit).size(value)[0] > w:
                fit -= 1
            im = font(fit).render(value, True, color)
            s.blit(im, im.get_rect(midleft=(x, y)))

    headers = ("Name", "Effect", "Cost", "Max")
    if title == "Rooms":
        headers = ("Name", "Effect", "Type", "")
    if title in ("Rarity", "Auras"):
        headers = (
            "Name",
            "Effect",
            "Threat",
            "Loot/XP" if title == "Rarity" else "Loot",
        )
    if title == "Bosses":
        headers = ("Boss", "Dodge and phase changes", "Echo cost", "Debut")
    if title.startswith("Foes"):
        headers = ("Enemy", "Counterplay", "Round E / N / H / X", "Threat")
    groups = sections(title)
    current = getattr(g, "subpage", 0) % len(groups)
    if len(groups) > 1:
        for i, label in enumerate(groups):
            rect = pg.Rect(26+i*150, 171, 144, 29)
            pg.draw.rect(s, GOLD if current == i else "#514433", rect, border_radius=6)
            text(label, *rect.center, 20, INK if current == i else "white")
    row(219, headers, GOLD, 24)
    for i, entry in enumerate(list(groups.values())[current]):
        y = 259 + i * 51
        pg.draw.rect(
            s, ("#40362b", "#302921")[i % 2], (26, y - 23, 1067, 46), border_radius=6
        )
        row(y, entry, "#fff1d9", 25)
        if title == "Rarity" and entry[0] in encounters.STRIPES:
            pg.draw.rect(s, encounters.RARITIES[entry[0]].color, (198, y - 12, 32, 24))
            for x in range(198, 222, 8):
                pg.draw.line(
                    s, encounters.STRIPES[entry[0]], (x, y + 11), (x + 8, y - 11), 4
                )
    text(
        "Left / Right or stick to browse    •    Up / Down for subtabs    •    Esc / B to return",
        425,
        659,
        23,
        "#dcc7a8",
    )
    pg.draw.rect(s, GOLD, BACK, border_radius=10)
    text("Back", *BACK.center, 28, INK)


MENU = ["Classic", "Rogue", "How to play", "Field Guide", "Quit"]


def menu_options(g):
    return ["New Game", "Load Game", "Back"] if g.rogue_menu else MENU


def pause_options(g):
    return (
        ["Resume", "Field Guide"] + (["My Character", "Save Game"] if g.run else []) + ["Main Menu"]
    )


def button(i, paused=False):
    if paused:
        return pg.Rect(298, 295 + 58 * i, 344, 48)
    return pg.Rect(388, 342 + i * 60, 344, 50)


def robot(s, x, y, i, k, stride=0, facing=0, dance=False, build=None):
    t = pg.time.get_ticks() / 1000 + i * 0.76
    col = COLORS[i]
    dark = "#201f19"
    bounce = round(2 * math.sin(4 * t) - 3 * abs(stride))
    if dance:
        bounce -= round(5 * abs(math.sin(5 * t)))

    def rect(c, a, b, w, h, r=3):
        pg.draw.rect(
            s,
            c,
            (x + round(a * k), y + round(b * k), w * k, h * k),
            border_radius=r * k,
        )

    def circle(c, a, b, r):
        pg.draw.circle(s, c, (x + round(a * k), y + round(b * k)), r * k)

    pg.draw.ellipse(
        s, "#211c15" if k > 1 else "#428461", (x - 22 * k, y + 18 * k, 44 * k, 9 * k)
    )
    if build:
        layers = attire.Outfit(s, x, y, k, build, t, stride, bounce, col)
        layers.back()
    for sign in (-1, 1):
        lift = min(0, sign * stride * 8)
        rect(dark, sign * 10 - 8, 13 + lift, 16, 12, 4)
        rect(col, sign * 10 - 6, 16 + lift, 12, 6)
        wave = sign * stride * 8
        if dance:
            wave = -12 + 9 * math.sin(6 * t + sign)
        rect(dark, sign * 21 - 5, 3 + bounce + wave, 10, 14, 5)
        rect(col, sign * 21 - 3, 5 + bounce + wave, 6, 8)
    y += bounce * k
    rect(dark, -16, 0, 32, 18, 6)
    rect(col, -13, 1, 26, 14)
    rect(dark, -7, 8, 14, 5)
    rect("white", -5, 9, 3 + i * 2, 2)
    for sign in (-1, 1) if i % 2 else (0,):
        a = sign * 12
        rect(dark, a - 1, -26, 3, 10)
        circle(dark, a, -26, 4)
        circle("white" if math.sin(t * 7) > 0 else col, a, -26, 2)
    r = [4, 7, 3, 5][i % 4]
    rect(dark, -23, -21, 46, 29, r)
    rect(col, -21, -19, 42, 25, r)
    rect("#ede3c5", -16, -19, 32, 1)
    rect("#665842", -18, 4, 36, 2)
    for j in range(4):
        rect("#775c42", -12 + j * 6, 12, 4, 2, 0)
    rect("#fff2c7", -14, -17, 7, 2, 0)
    rect("#806442", 9, -17, 6, 2, 0)
    for side in (-19, 19):
        circle("#494537", side, -9, 2)
        circle("#ddc9a6", side, -10, 1)
    rect(dark, -17, -14, 34, 17, 3)
    for sign in (-1, 1):
        h = 2 if t % 3 < 0.13 else 7
        rect(
            col, sign * 7 - 2 + 3 * facing.real, -6 - h // 2 + 2 * facing.imag, 5, h, 2
        )

    if build:
        layers.front()


@lru_cache(248)
def burst(frame, variant, red=False):
    surface = pg.Surface((120, 120), pg.SRCALPHA)
    t = frame / 31
    fade = int(255 * (1 - t**2))
    r = math.sin(math.pi * t**0.56) ** 0.6
    for size, color, opacity in [
        (49, "#ff6428", 0.28),
        (37, "#ff5222", 0.9),
        (30, "#ffb429", 1),
        (22, "#fff19c", 1),
        (13, "#fffdec", 1),
    ]:
        c = pg.Color(color)
        c.a = int(fade * opacity)
        pg.draw.circle(surface, c, (60, 60), int(size * (0.32 + 0.68 * r)))
    pg.draw.circle(
        surface, (255, 239, 153, int(160 * (1 - t))), (60, 60), int(18 + 37 * t), 2
    )
    for i in range(10):
        angle = i * 2.4 + variant
        radius = (29 + i * 3) * (1 - (1 - t) ** 3)
        x = 60 + math.cos(angle) * radius
        y = 60 + math.sin(angle) * radius - 9 * t
        pg.draw.circle(surface, (255, 225, 122, fade), (x, y), max(1, int(5 * (1 - t))))
    if red:
        surface.fill((255, 42, 60), special_flags=pg.BLEND_RGB_MULT)
    return surface


@lru_cache(None)
def timber():
    surface = pg.Surface((1280, 720))
    rng = random.Random(27)
    for y in range(0, 720, 79):
        base = rng.randint(35, 43)
        surface.fill((base, base - 5, base - 11), (0, y, 1280, 79))
        for _ in range(620):
            x = rng.randrange(-130, 1280)
            h = y + rng.randrange(79)
            v = base + rng.randint(-6, 6)
            pg.draw.line(
                surface,
                (v, v - 5, v - 11),
                (x, h),
                (x + rng.randrange(10, 160), h + rng.randrange(-1, 2)),
            )
        pg.draw.line(surface, "#161513", (0, y), (1280, y), 2)
        pg.draw.line(surface, "#483e31", (0, y + 2), (1280, y + 2))
        for x in (11, 1268):
            pg.draw.circle(surface, "#181614", (x, y + 11), 3)
    return surface


@lru_cache(None)
def terrain(kind, variant):
    rng = random.Random(variant)
    tile = pg.Surface((60, 60), pg.SRCALPHA)

    def slab(color, x, y, w, h, r=2):
        pg.draw.rect(tile, color, (x, y, w, h), border_radius=r)

    def line(color, a, b, w=1):
        pg.draw.line(tile, color, a, b, w)

    if kind == "earth":
        tile.fill(rng.choice(["#918565", "#918669", "#948969", "#8e8264"]))
        for _ in range(140):
            x, y = rng.randrange(60), rng.randrange(60)
            line(
                rng.choice(["#aa9974", "#807658", "#9f926d", "#766e55"]),
                (x, y),
                (x + rng.randrange(1, 5), y),
            )
        for _ in range(rng.randrange(4)):
            x, y = rng.randrange(60), rng.randrange(60)
            for k in (-4, 0, 4):
                line("#636642", (x, y), (x + k, y - rng.randrange(3, 10)), 2)
    if kind == "stone":
        slab("#35352e", 0, 0, 60, 60, 4)
        slab("#565448", 2, 3, 56, 54, 4)
        slab("#bbb29a", 2, 1, 56, 48, 5)
        slab(rng.choice(["#858475", "#908c7e", "#838378"]), 4, 5, 52, 45, 5)
        for _ in range(90):
            x, y = rng.randrange(6, 54), rng.randrange(6, 48)
            line(
                rng.choice(["#777568", "#9a9987", "#aaa48d"]),
                (x, y),
                (x + rng.randrange(1, 5), y),
            )
        x = rng.randrange(9, 45)
        pg.draw.lines(
            tile, "#57594e", False, [(x, 2), (x + 6, 10), (x + 3, 14), (x + 9, 21)], 2
        )
        for _ in range(rng.randrange(6, 23)):
            pg.draw.circle(
                tile,
                rng.choice(["#59623b", "#787e4b", "#949557"]),
                (rng.randrange(3, 27), rng.randrange(36, 51)),
                rng.randrange(1, 5),
            )
    if kind == "crate":
        slab("#443224", 3, 4, 54, 56, 3)
        for j in range(4):
            y = 5 + 12 * j
            slab(rng.choice(["#a56737", "#905732", "#985c34"]), 6, y, 48, 11)
            for _ in range(7):
                x, h = rng.randrange(8, 39), y + rng.randrange(10)
                line("#714226", (x, h), (x + 13, h))
        line("#59361e", (10, 47), (50, 10), 11)
        line("#c48a52", (10, 45), (50, 8), 8)
        for y in (5, 45):
            slab("#b67941", 5, y, 50, 8)
            line("#edbc7f", (6, y), (53, y))
            for x in (10, 50):
                pg.draw.circle(tile, "#45382a", (x, y + 4), 2)
    return tile


def landscape(floor, height=H):
    field = pg.Surface((W * 60, height * 60))
    for x in range(W):
        for y in range(height):
            z = complex(x, y)
            field.blit(
                terrain("stone" if z not in floor else "earth", (x * 17 + y * 31) % 43),
                (60 * x, 60 * y),
            )
            if z in floor and z - 1j not in floor:
                pg.draw.rect(field, "#625d47", (60 * x, 60 * y, 60, 5))
    return field


@lru_cache(1)
def arena_buffer():
    # The scaled image is copied to the window before the next draw.
    return pg.Surface((882, 630))


def draw(s, g, pads, *, compact=False, fast=False):
    def scale_arena(source):
        scale = pg.transform.scale if fast else pg.transform.smoothscale
        return scale(source, (882, 630), arena_buffer())

    def box(color, x, y, w, h, r=8):
        pg.draw.rect(s, color, (x, y, w, h), border_radius=r)

    def dot(color, x, y, r):
        pg.draw.circle(s, color, (x, y), r)

    def text(msg, x, y, size=25, color="white"):
        im = font(size).render(str(msg), True, color)
        s.blit(im, im.get_rect(center=(x, y)))

    s.blit(timber(), (0, 0))
    if g.mode == "Character":
        character.draw(s, g, robot, COLORS, font)
        return
    if g.mode == "Shop":
        forge.workshop(g, text, box, s)
        return
    if g.mode in ("Menu", "Lobby", "Help", "Upgrades"):
        s = s.subsurface((80, 5, 1120, 710))
    if g.mode == "Lobby":
        muted = "#d3bea0"
        text("ROGUE  /  CO-OP" if g.rogue else "CLASSIC LOBBY", 560, 76, 67, GOLD)
        text(
            f"{len(g.seats)} / 4 joined      •      {len(pads)} controllers connected",
            560,
            130,
            26,
            muted,
        )
        if g.rogue:
            text(
                (f"Round {g.checkpoint['round']}  /  Join in saved order  /  Fresh map"
                 if g.checkpoint else "Start unbound   /   Choose your class after round 2"),
                560,
                157,
                22,
                GOLD,
            )
        for i, col in enumerate(COLORS):
            x = 176 + i * 256
            ready = i < len(g.seats)
            box(col if ready else "#70604b", x - 116, 177, 232, 284, 21)
            box("#504536" if ready else "#393328", x - 113, 180, 226, 278, 18)
            text(f"P{i + 1}", x, 216, 34, col)
            robot(s, x, 306, i, 2, dance=ready)
            text(
                g.seats[i] if ready else "Open seat",
                x,
                384,
                29,
                "white" if ready else muted,
            )
            text(
                (f"Lv {g.checkpoint['players'][i]['level']}  /  {g.checkpoint['players'][i]['job'] or 'Unbound'}"
                 if g.checkpoint and i < len(g.checkpoint["players"]) else
                 "New player" if g.checkpoint else
                 "READY" if ready else ("No bots" if g.rogue else "Bot if empty")),
                x,
                427,
                23,
                col if ready else muted,
            )
        text("Press A / Cross or Space to join or leave", 560, 508, 32)
        text(
            "Second keyboard player: hold Right Shift and press Space",
            560,
            544,
            23,
            muted,
        )
        box(GOLD if g.seats else "#554935", 320, 577, 480, 60, 15)
        text(
            "Enter / Start to begin" if g.seats else "Waiting for a player",
            560,
            607,
            33,
            INK if g.seats else muted,
        )
        text("Esc / B back", 158, 674, 23, muted)
        text(
            (
                f"{LEVELS[g.level]}   /   Saved difficulty" if g.checkpoint else
                f"<   {LEVELS[g.level]}   /   Starting threat {encounters.threat(1, g.level)}   >"
                if g.rogue
                else f"<   Bots   {LEVELS[g.level]}   >"
            ),
            560,
            674,
            29,
            GOLD,
        )
        text("" if g.checkpoint else "Left / Right to change", 929, 674, 23, muted)
        return
    if g.mode == "Upgrades":
        draw_guide(s, g, text)
        return
    if g.mode in ("Menu", "Help"):
        if g.mode == "Help":
            text("HOW TO PLAY", 560, 110, 66, GOLD)
            for i, line in enumerate(
                [
                    "Rogue: hunt key carriers and approach doors to unlock them.",
                    "Join with A / Cross or Space. Use Right Shift + Space for arrows.",
                    "WASD + Space     /     Arrow keys + Right Shift",
                    "Controller stick or D-pad + A / Cross",
                    "Rogue dash with Left Alt (WASD), Right Alt (arrows) or B / Circle.",
                    "Classic crates hide upgrades. Rogue crates drop coins.",
                    "Enter / Start to play or pause     M for sound",
                ]
            ):
                text(line, 560, 202 + i * 51, 28)
            text("Enter / A / Click to return", 560, 614, 30, GOLD)
            return
        text("R O G U E" if g.rogue_menu else "T H E    O L D    Q U A R R Y", 560, 58, 25, "#d3bea0")
        text("BOGUE", 560, 151, 146, "#895932")
        text("BOGUE", 560, 142, 146, GOLD)
        for i in range(4):
            robot(s, 329 + i * 154, 282, i, 2, dance=True)
        for i, title in enumerate(menu_options(g)):
            area = button(i)
            active = i == g.choice
            pg.draw.rect(
                s, "#96633c" if active else "#18140f", area.move(0, 5), border_radius=14
            )
            pg.draw.rect(s, GOLD if active else "#554935", area, border_radius=14)
            text(title, *area.center, 33, INK if active else "white")
        text(
            g.notice or "Up / Down to choose     Enter / A to select     Mouse supported",
            560,
            650,
            24,
            "#d3bea0",
        )
        return
    text("BOGUE", 122, 36, 57, "#855431")
    text("BOGUE", 122, 32, 57, GOLD)
    text(
        (
            f"ROGUE    /    {trials.threat_label(g.run)}"
            if g.run
            else "T H E    O L D    Q U A R R Y"
        ),
        470,
        32,
        23,
        "#d3bea0",
    )
    t = max(0, math.ceil(g.time))
    text(
        f"R {g.run.round}" if g.run else f"{t // 60}:{t % 60:02}",
        844,
        32,
        41,
    )
    box("#a47c4b", 21, 54, 898, 646, 8)
    box("#211e19", 24, 57, 892, 640, 6)
    window = s
    offset = pan = 0
    if g.run:
        m = g.run.map
        if g.run.dimension:
            s = pg.Surface((1260, 900))
        offset = round(g.run.top * 60)
        pan = round(g.run.left * 60)
        if not g.run.dimension:
            # Cache a small margin around the camera, independent of dungeon size.
            view = pg.Rect(pan, offset, W * 60, g.run.view * 60)
            if g.landscape is None or not g.scenery.contains(view):
                x, y = pan // 60 - 5, offset // 60 - 5
                g.landscape = dungeon.background(g.floor, g.run.view + 11, x, x + W + 11, y)
                g.scenery = g.landscape.get_rect(topleft=(x * 60, y * 60))
            s = g.landscape.subsurface(view.move(-g.scenery.x, -g.scenery.y)).copy()
    else:
        if g.landscape is None:
            g.landscape = landscape(g.floor)
        s = g.landscape.copy()

    def xy(z):
        return round(30 + 60 * z.real) - pan, round(30 + 60 * z.imag) - offset

    if g.run:
        advanced.ground(g.run, s, xy)
        alchemy.paint(g.run, s, xy)
        if not g.run.dimension:
            trials.ground(g.run.map, s, xy)
    for z in g.crates:
        x, y = xy(z)
        if x < -90 or x > s.get_width() + 30 or y < -30 or y > s.get_height() + 30:
            continue
        variant = int(z.real + z.imag * W) % 17
        if g.run:
            mate = m.pairs.get(z)
            if mate in g.crates and mate.real < z.real:
                continue
            tile = dungeon.crate(mate in g.crates, variant)
        else:
            tile = terrain("crate", variant)
        s.blit(tile, (x - 30, y - 30))
    for z in g.items.keys() | g.bombs.keys():
        x, y = xy(z)
        if z in g.items:
            dot(INK, x, y, 21)
            dot(GOLD, x, y - 2, 18)
            text(g.items[z], x, y, 25, INK)
        if z in g.bombs:
            if g.run:
                owner, due, _ = g.bombs[z]
                left = g.time - due
                build = g.run.builds[owner]
                if build.job == "Alchemist":
                    alchemy.flask(s, x, y, build, left)
                    continue
                pulse = round(3 * math.sin(40 * left))
                dot("#db6e35" if left < 0.7 else "#b39262", x, y + 4, 28 + pulse)
            dot(INK, x, y + 4, 27 if g.run else 22)
            dot("#888fc4", x - 7, y - 3, 5)
            dot("#ff6242", x + 9, y - 18, 7)
    if g.run:
        g.run.paint(s, xy, font)
    # Join adjacent blast centers with a tapering ribbon of light.
    red = set()
    if g.run:
        for blast in g.run.explosions:
            if blast.build.holy_demolitionist:
                red.update(blast.cells)
    for z, remaining in g.fire.items():
        for d in (1, 1j):
            if z + d in g.fire:
                life = min(1, min(remaining, g.fire[z + d]) / 0.38)
                width = math.sin(math.pi * life**1.7) ** 0.6
                colors = ("#ff7338", "#ffc441", "#fff9b8")
                if z in red and z + d in red:
                    colors = ("#b81022", "#f21b32", "#ff5050")
                for size, color in zip((49, 36, 21), colors):
                    pg.draw.line(s, color, xy(z), xy(z + d), int(size * width))
    for z, remaining in g.fire.items():
        x, y = xy(z)
        frame = max(0, min(30, int((1 - remaining / 0.38) * 31)))
        s.blit(burst(frame, int(z.real + z.imag * W) % 4, z in red), (x - 60, y - 60))
    for i, p in enumerate(g.players):
        col = COLORS[i]
        if p.alive:
            x, y = xy(p.pos)
            robot(
                s,
                x,
                y,
                i,
                1,
                math.sin(p.stride),
                p.facing,
                g.mode == "Finished",
                p.build if g.run else None,
            )
            if cell(p.pos) in g.bombs:
                dot("#ff5326", x + 17, y - 15, 7)
    if g.run:
        # Keep the HUD sharp while quantizing the arena to a two-pixel art grid.
        dungeon.lights(g.run, s, xy, fast=fast)
        if not g.run.dimension:
            g.run.map.paint(s, xy, font)
            trials.overlay(g.run.map, s, xy, font)
        shake = g.run.shake * 8
        width = 882
        arena = scale_arena(s)
        factor = 630 / s.get_height()

        def screen(z):
            x, y = xy(z)
            return round(x * width / 1260), round(y * factor)

        rogue.bars(arena, g, screen, COLORS, factor)
        chambers.pointers(g.run, arena, screen)
        window.blit(
            arena,
            (
                29 + round(shake * math.sin(119 * g.run.elapsed)),
                62 + round(shake * math.cos(87 * g.run.elapsed)),
            ),
        )
    else:
        window.blit(scale_arena(s), (29, 62))
    s = window
    if g.run:
        rogue.boss_bars(s, g.run, font)
    if compact:
        return  # The browser supplies its own controls and party HUD.
    for i, p in enumerate(g.players):
        col = COLORS[i]
        if g.run and i < len(g.seats):
            b = p.build
            y = 142 + i * 122
            box("#40372e", 945, y, 304, 116)
            text(f"P{i+1}  {g.seats[i]}  {b.job or 'Unbound'}", 1042, y+14, 20, col)
            if p.alive:
                pg.draw.rect(s, INK, (1150, y+9, 86, 10))
                pg.draw.rect(s, col, (1151, y+10, round(84*p.hp/b.maxhp), 8))
            else:
                text("OUT", 1194, y+14, 20, GOLD)
            text(
                f"Lv {b.level}   Dash {p.dash_charges}/{p.dash_max}   {forge.control(g.seats[i])} {math.ceil(p.cool)}s"
                + (
                    f"   {'Void' if b.void else 'Holy'} +{forge.bonus(g.run, b)}"
                    if b.holy
                    else ""
                ),
                1097,
                y + 34,
                19,
            )
            for k, material in enumerate(forge.MATERIALS):
                xx = 960 + k*59
                forge.icon(s, material, xx, y+56, 21)
                text(f"{b.bag[material]:g}", xx+27, y+56, 18)
            owned = [name for name, rank in b.ranks.items() if rank]
            columns = max(13, (len(owned)+1)//2)
            step = 292//columns
            for k, name in enumerate(owned):
                forge.icon(s, name, 952+step//2+k%columns*step, y+79+k//columns*21, min(step,21))
            box(col, 951, y+112, int(292*b.xp/b.threshold), 3, 1)
            continue
        h = 197 + i * 55
        box("#504536", 966, h - 23, 262, 46)
        text(f"P{i + 1}", 994, h, 26, col)
        name = g.seats[i] if i < len(g.seats) else "CPU"
        if g.run and p.alive and i < len(g.seats):
            if p.build.holy:
                name += f"  {'Void' if p.build.void else 'Holy'} +{forge.bonus(g.run, p.build)}"
            text(name, 1090, h - 9, 18)
            status = f"Dash {p.dash_charges}/{p.dash_max}"
            if p.dash_recovery:
                status += f"  {math.ceil(p.dash_recovery)}s"
            text(status, 1090, h + 10, 18, col)
        else:
            text(name if p.alive else "OUT", 1090, h)
        if not g.run:
            text(str(g.wins[i]), 1198, h, 26, GOLD)
    text(g.result or g.mode, 1097, 65, 34 if g.run else 41, GOLD)
    text(
        (
            (
                g.run.hint
                if g.run.hint_time > 0
                else f"Rooms {len(g.run.map.order)}/{len(g.run.map.rooms)}    Keys {g.run.map.keys}"
            )
            if g.run
            else f"{len(pads)} gamepads connected"
        ),
        1097,
        108,
        23,
    )
    if not g.run:
        text("PLAYER           INPUT            WINS", 1097, 153, 19, "#d3bea0")
    pause_y = 638 if g.run else 416
    box(GOLD, 966, pause_y, 262, 52, 12)
    text(
        {
            "Lobby": "Start battle",
            "Paused": "Resume",
            "Finished": "Rematch",
            "Playing": "Pause",
        }[g.mode],
        1097,
        pause_y+26,
        30,
        INK,
    )
    if not g.run:
        text("Enter / Start", 1097, 492, 24)
    if g.run:
        engineer = any(b.job == "Engineer" for b in g.run.builds)
        controls = "X / E / R Ctrl   Tap to charge, hold to build" if engineer else "Hold X / E / Right Ctrl for skills"
        text(controls, 202, 710, 21)
    else:
        text("Drop controls", 1097, 534, 25, GOLD)
        for i, line in enumerate(
            [
                "WASD   +   Space",
                "Arrows   +   Right Shift",
                "Stick / D-pad   +   A / Cross",
            ]
        ):
            text(line, 1097, 562 + i * 27, 22)
        text("+  Capacity       R  Range       >>  Speed", 262, 710, 21)
    text(
        "F11  Fullscreen     F2  Menu     G  Music     M  Sound "
        + ("off" if g.mute else "on"),
        955,
        710,
        21,
        "#d7c8af",
    )
    if g.mode == "Paused":
        shade = pg.Surface((882, 630), pg.SRCALPHA)
        shade.fill((9, 10, 30, 155))
        s.blit(shade, (29, 62))
        box(INK, 262, 214, 416, 426, 20)
        text("PAUSED", 470, 263, 48, GOLD)
        for i, title in enumerate(pause_options(g)):
            area = button(i, True)
            active = i == g.choice
            pg.draw.rect(s, GOLD if active else "#554935", area, border_radius=12)
            text(title, *area.center, 31, INK if active else "white")
        text(
            (
                "Ends battle and resets scores"
                if g.choice == len(pause_options(g)) - 1
                else (g.notice or "Save progress / restart this round on load")
                if pause_options(g)[g.choice] == "Save Game"
                else "A / Enter to select"
            ),
            470,
            608,
            23,
            "#d7c8af",
        )
    elif g.mode == "Finished":
        box(INK, 262, 315, 416, 100, 18)
        text(g.result or g.mode, 470, 353, 44, GOLD)
        text("Enter / Start to continue", 470, 389, 23)


def direction(pad):
    digital = sum(
        d for button, d in zip((14, 13, 12, 11), DIR) if pad.get_button(button)
    )
    if digital:
        return digital
    stick = complex(pad.get_axis(0), pad.get_axis(1)) / 32768
    magnitude = abs(stick)
    # Short Joy-Con sticks can drift at rest and stop short of SDL's maximum.
    joycon = "joycon" in (pad.name or "").lower().replace("-", "").replace(" ", "")
    inner, outer = (0.27, 0.88) if joycon else (0.2, 1.0)
    if magnitude <= inner:
        return 0
    return stick / magnitude * min(1, (magnitude - inner) / (outer - inner))


def configure_controllers():
    # SDL decides whether to combine Joy-Cons during joystick initialization.
    os.environ.setdefault("SDL_JOYSTICK_HIDAPI_JOY_CONS", "1")
    os.environ.setdefault("SDL_JOYSTICK_HIDAPI_COMBINE_JOY_CONS", "0")
    os.environ.setdefault("SDL_JOYSTICK_HIDAPI_VERTICAL_JOY_CONS", "0")
    os.environ.setdefault("SDL_GAMECONTROLLER_USE_BUTTON_LABELS", "0")


def main():
    configure_controllers()
    font.cache_clear()
    tone.cache_clear()
    pg.mixer.pre_init(44100, -16, 1)
    pg.init()
    try:
        controller.init()
    except pg.error as exc:
        print("Controller support unavailable:", exc)
    pg.display.set_caption("Bogue v0.4")
    desktop = pg.display.get_desktop_sizes()[0]
    screen = pg.Surface((1280, 720))

    def display(full):
        if full:
            try:
                output = pg.display.set_mode((0, 0), pg.FULLSCREEN)
            except (pg.error, RuntimeError) as exc:
                print("Fullscreen unavailable:", exc)
                return display(False)
        else:
            unit = max(1, min(80, int(min(desktop[0] / 16, desktop[1] / 9) * 0.88)))
            output = pg.display.set_mode((unit * 16, unit * 9))
        view = screen.get_rect().fit(output.get_rect())
        output.fill("black")
        return output, view, full

    output, view, fullscreen = display(True)
    clock = pg.time.Clock()
    game = Game()
    game.mode = "Menu"
    game.choice = 0
    previous = horizontal = 0
    music = True
    track = "drift"
    if pg.mixer.get_init():
        pg.mixer.music.load(str(AUDIO / "drift.ogg"))
        pg.mixer.music.set_volume(0.32)
        pg.mixer.music.play(-1)

    def reset_menu():
        nonlocal game
        level = game.level
        muted = game.mute
        game = Game()
        game.level = level
        game.mute = muted
        game.mode = "Menu"
        game.choice = 0
        held.clear()

    def select():
        if game.mode == "Paused":
            if game.choice == 0:
                game.start()
            elif game.choice == 1:
                game.guide_return = "Paused"
                game.mode = "Upgrades"
                game.page = list(GUIDE).index("Foes 1" if game.run else "Classic")
                held.clear()
            elif pause_options(game)[game.choice] == "My Character":
                character.show(game)
                held.clear()
            elif pause_options(game)[game.choice] == "Save Game":
                try:
                    saves.save(game.run)
                    game.notice = f"Round {game.run.round} saved"
                except (OSError, ValueError):
                    game.notice = "Could not save game"
            else:
                reset_menu()
            return
        if game.mode == "Help":
            game.mode = "Menu"
        elif game.rogue_menu:
            if game.choice == 2:
                reset_menu()
                return
            if game.choice == 1:
                try:
                    game.checkpoint = saves.load()
                except FileNotFoundError:
                    game.notice = "No saved game yet"
                    return
                except (OSError, ValueError):
                    game.notice = "Could not read saved game"
                    return
                game.level = game.checkpoint["difficulty"]
            game.mode = "Lobby"
            game.rogue_menu = False
            game.notice = ""
            game.choice = 0
        elif MENU[game.choice] == "Rogue":
            game.rogue = game.rogue_menu = True
            game.choice = 0
        elif MENU[game.choice] == "Quit":
            pg.event.post(pg.event.Event(pg.QUIT))
        else:
            game.rogue = game.choice == 1
            if not game.rogue:
                game.level = min(2, game.level)
            game.guide_return = "Menu"
            game.page = 0
            game.mode = ["Lobby", "Lobby", "Help", "Upgrades"][game.choice]
        game.sound(800)

    def navigate(delta):
        game.choice = (game.choice + delta) % len(
            pause_options(game) if game.mode == "Paused" else menu_options(game)
        )
        game.sound(550)

    pads = {}
    held = []
    while True:
        dt = min(0.06, clock.tick(60) / 1000)
        game.dash_requests.clear()
        for e in pg.event.get():
            if e.type == pg.KEYDOWN and e.key == pg.K_F11:
                output, view, fullscreen = display(not fullscreen)
                continue
            if e.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN):
                x, y = e.pos
                x = (x - view.x) * 1280 // view.w
                y = (y - view.y) * 720 // view.h
                if game.mode in ("Menu", "Lobby", "Help", "Upgrades"):
                    x -= 80
                    y -= 5
                e.pos = (x, y)
            if e.type == pg.KEYDOWN and e.key in (pg.K_m, pg.K_g):
                if e.key == pg.K_m:
                    game.mute = not game.mute
                else:
                    music = not music
                if pg.mixer.get_init():
                    pg.mixer.music.set_volume(0.32 if music and not game.mute else 0)
                continue
            if (
                game.mode == "Lobby" and not game.checkpoint
                and e.type == pg.KEYDOWN
                and e.key in (pg.K_LEFT, pg.K_RIGHT, pg.K_a, pg.K_d)
            ):
                game.level = (
                    game.level + (1 if e.key in (pg.K_RIGHT, pg.K_d) else -1)
                ) % (4 if game.rogue else 3)
                game.sound(550)
                continue
            if e.type == pg.QUIT:
                pg.quit()
                return
            if e.type == pg.CONTROLLERDEVICEADDED:
                try:
                    pad = controller.Controller(e.device_index)
                except (pg.error, IndexError) as exc:
                    print("Could not open controller:", exc)
                    continue
                label = next(
                    f"Pad {i}"
                    for i in range(1, len(pads) + 2)
                    if all(v[0] != f"Pad {i}" for v in pads.values())
                )
                pads[pad.id] = (label, pad)
            if e.type == pg.CONTROLLERDEVICEREMOVED:
                old = pads.pop(e.instance_id, None)
                if old and old[0] in game.seats:
                    if game.mode == "Playing":
                        game.start()
                    if game.mode == "Lobby":
                        game.action(old[0])
            if e.type == pg.KEYUP and e.key in held:
                held.remove(e.key)
            if (e.type == pg.KEYDOWN and e.key == pg.K_F2) or (
                e.type == pg.CONTROLLERBUTTONDOWN and e.button == 4
            ):
                reset_menu()
                continue
            if game.mode == "Lobby" and (
                (e.type == pg.KEYDOWN and e.key == pg.K_ESCAPE)
                or (e.type == pg.CONTROLLERBUTTONDOWN and e.button == 1)
            ):
                reset_menu()
                continue
            if game.mode == "Upgrades":
                guide_input(game, e)
                continue
            if game.mode == "Character":
                character.event(game, e)
                held.clear()
                continue
            if game.mode == "Shop":
                if e.type == pg.KEYDOWN and e.key == pg.K_TAB:
                    character.show(game, "WASD")
                elif e.type == pg.CONTROLLERBUTTONDOWN and e.button == 2:
                    character.show(game, pads.get(e.instance_id, (None,))[0])
                elif (
                    e.type == pg.MOUSEBUTTONDOWN
                    and e.button == 1
                    and forge.sheet_seat(game, e.pos)
                ):
                    character.show(game, forge.sheet_seat(game, e.pos))
                else:
                    forge.shop_event(game, e, pads)
                held.clear()
                continue
            paused = game.mode == "Paused"
            if paused and (
                (e.type == pg.KEYDOWN and e.key == pg.K_ESCAPE)
                or (e.type == pg.CONTROLLERBUTTONDOWN and e.button in (1, 6))
                or (
                    e.type == pg.MOUSEBUTTONDOWN
                    and e.button == 1
                    and pg.Rect(966, 638 if game.run else 416, 262, 52).collidepoint(e.pos)
                )
            ):
                game.start()
                continue
            if game.mode in ("Menu", "Help", "Paused"):
                if e.type == pg.KEYDOWN:
                    if e.key in (pg.K_RETURN, pg.K_SPACE):
                        select()
                    elif e.key == pg.K_ESCAPE:
                        reset_menu()
                    elif game.mode in ("Menu", "Paused"):
                        if e.key in (pg.K_w, pg.K_UP):
                            navigate(-1)
                        if e.key in (pg.K_s, pg.K_DOWN):
                            navigate(1)
                if e.type == pg.CONTROLLERBUTTONDOWN:
                    if e.button in (0, 6):
                        select()
                    elif e.button == 1:
                        reset_menu()
                if e.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN):
                    click = e.type == pg.MOUSEBUTTONDOWN and e.button == 1
                    if game.mode == "Help":
                        if click:
                            select()
                    else:
                        for i in range(len(pause_options(game) if paused else menu_options(game))):
                            if button(i, paused).collidepoint(e.pos):
                                game.choice = i
                                if click:
                                    select()
                                break
                continue
            if e.type == pg.CONTROLLERBUTTONDOWN and e.instance_id in pads:
                name = pads[e.instance_id][0]
                if (
                    game.run
                    and e.button == pg.CONTROLLER_BUTTON_B
                    and game.mode == "Playing"
                ):
                    game.dash_requests.add(name)
                if e.button == 0:
                    game.action(name)
                if e.button == 6:
                    game.start()
            if e.type == pg.WINDOWFOCUSLOST:
                held.clear()
                if game.mode == "Playing":
                    game.start()
            if (
                game.mode != "Lobby"
                and e.type == pg.MOUSEBUTTONDOWN
                and e.button == 1
                and pg.Rect(966, 638 if game.run else 416, 262, 52).collidepoint(e.pos)
            ):
                game.start()
            if e.type == pg.KEYDOWN and e.key not in held:
                held.append(e.key)
                if game.run and game.mode == "Playing" and e.key in DASH_KEYS:
                    game.dash_requests.add(DASH_KEYS[e.key])
                if e.key == pg.K_SPACE:
                    game.action(
                        "Arrows"
                        if game.mode == "Lobby" and pg.K_RSHIFT in held
                        else "WASD"
                    )
                if e.key == pg.K_RSHIFT and game.mode != "Lobby":
                    game.action("Arrows")
                if e.key == pg.K_RETURN or (
                    e.key == pg.K_ESCAPE and game.mode in ("Playing", "Paused")
                ):
                    game.start()

        moves = {name: direction(pad) for name, pad in pads.values() if pad.attached()}

        def menu_axis(values):
            return next((1 if v > 0 else -1 for v in values if abs(v) > 0.52), 0)

        side = menu_axis(d.real for d in moves.values())
        if game.mode == "Lobby" and not game.checkpoint and side and side != horizontal:
            game.level = (game.level + side) % (4 if game.rogue else 3)
            game.sound(550)
        if game.mode == "Upgrades" and side and side != horizontal:
            game.subpage = 0
            game.page = (game.page + side) % len(GUIDE)
            game.sound(550)
        if game.mode == "Character" and side and side != horizontal:
            character.move(game, side=side)
        horizontal = side
        vertical = menu_axis(d.imag for d in moves.values())
        if game.mode == "Character" and vertical and vertical != previous and not side:
            character.move(game, step=vertical)
        if game.mode == "Upgrades" and vertical and vertical != previous and not side:
            shift_guide(game, vertical)
            game.sound(550)
        if game.mode in ("Menu", "Paused") and vertical and vertical != previous:
            navigate(vertical)
        previous = vertical
        for name, keys in KEYS.items():
            moves[name] = sum(d for key, d in zip(keys, DIR) if key in held)
        if game.mode == "Shop":
            forge.shop_axes(game, moves)
        if game.run:
            game.run.buttons = {
                name
                for name, pad in pads.values()
                if pad.attached() and pad.get_button(2)
            }
            if pg.K_e in held:
                game.run.buttons.add("WASD")
            if pg.K_RCTRL in held:
                game.run.buttons.add("Arrows")
        desired = (
            "iron" if game.rogue and game.mode not in ("Menu", "Help") else "drift"
        )
        if track != desired and pg.mixer.get_init():
            track = desired
            pg.mixer.music.load(str(AUDIO / (track + ".ogg")))
            pg.mixer.music.set_volume(0.32 if music and not game.mute else 0)
            pg.mixer.music.play(-1)
        game.tick(dt, moves)
        draw(screen, game, pads)
        if view.size == screen.get_size():
            output.blit(screen, view)
        else:
            pg.transform.smoothscale(screen, view.size, output.subsurface(view))
        pg.display.flip()


if __name__ == "__main__":
    main()
