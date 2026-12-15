"""Rogue room difficulty, encounter rules and environmental effects."""
from dataclasses import dataclass, field
import math
import random

import pygame as pg
import encounters
from tactics import cell

TYPES = ("Cursed", "Blood", "Inferno", "Frozen", "Toxic", "Darkness",
         "Golden", "Arena", "Graveyard", "Elite", "Survival", "Sacrifice")
MODS = ("Frenzy", "Armored", "Explosive", "Regeneration", "Swarm",
        "Gravity", "Reinforcements")
BUDGET = (100, 115, 130, 150, 175, 200, 230, 260, 300)
BRANCH = (100, 110, 125, 145, 170)
LOOT = (100, 115, 135, 160, 200)
ODDS = ((95, 5, 0), (85, 14, 1), (75, 22, 3), (65, 30, 5), (55, 35, 10))
DANGER = {"Normal": "#70ef98", "Dangerous": "#ffed67", "Severe": "#ff993f",
          "Deadly": "#ff5158", "Cursed": "#d68aff", "Boss": "#fff4db"}


@dataclass
class Rules:
    depth: int = 1
    branch: int = 0
    dead_end: bool = False
    kind: str = "Standard"
    mods: tuple = ()
    boss: bool = False
    elapsed: float = 0
    started: bool = False
    done: bool = False
    killed: int = 0
    total: int = 0
    swarm_cost: int = 0
    extra: list = field(default_factory=list)
    waves: list = field(default_factory=list)
    marks: dict = field(default_factory=dict)
    next_mark: float = 1
    offered: bool = False

    @property
    def scale(self):
        return BUDGET[min(self.depth-1, 8)] * BRANCH[self.branch] / 10000

    @property
    def health(self):
        return (1 + .05 * min(self.depth-1, 8)) * (.7 if "Swarm" in self.mods else 1)

    @property
    def damage(self):
        return 1 + .05 * min(7, max(0, self.depth-2))

    @property
    def odds(self):
        return (35, 45, 20) if self.dead_end else ODDS[min(4, (self.depth-1)//2)]

    @property
    def loot(self):
        return LOOT[self.branch] / 100

    @property
    def danger(self):
        if self.boss:
            return "Boss"
        if self.kind == "Cursed":
            return "Cursed"
        score = self.scale + .25*len(self.mods) + .25*(self.kind != "Standard")
        return ("Normal" if score < 1.5 else "Dangerous" if score < 2 else
                "Severe" if score < 3 else "Deadly")

    def roll(self):
        if self.depth == 1 or self.boss:
            return
        if random.random() < .45:
            self.kind = random.choice(TYPES)
        tier = min(4, (self.depth-1)//2)
        if random.random() < tier * .2:
            self.mods = tuple(random.sample(MODS, random.randint(1, max(1, tier-1))))

    def adjust(self, e):
        if e.kind not in encounters.BASE:
            return
        e.hp = e.maxhp = e.maxhp * self.health
        e.power *= self.damage
        e.base_power = e.power
        e.attack_rate *= 1.25 if "Frenzy" in self.mods else 1
        e.room_armor = "Armored" in self.mods

    def prepare(self, room):
        group = room.pending
        regular = [s for s in group if s.kind in encounters.BASE]
        if not regular:
            return
        if "Swarm" in self.mods:
            swarm = [random.choice(regular) for _ in range(math.ceil(len(regular)*.5))]
            self.swarm_cost = sum(s.cost for s in swarm)
            group.extend(swarm)
        self.total = len(group)
        if "Reinforcements" in self.mods:
            self.extra = [random.choice(regular) for _ in range(max(1, self.total//3))]
        if self.kind == "Survival":
            self.waves = [[random.choice(regular) for _ in range(i)] for i in range(2, 6)]

    def waiting(self):
        return self.extra or (self.kind == "Survival" and not self.done)


def configure(m):
    # Doors are stored parent first. Derive depth independently of physical rows.
    parent = {d.targets[1]: d.targets[0] for d in m.doors}
    main = {m.last}
    i = m.last
    while i != 1:
        i = parent[i]
        main.add(i)
    for i, room in m.rooms.items():
        prev = m.rooms[parent[i]].rules if i != 1 else None
        room.rules = Rules(1 if not prev else prev.depth+1,
                           0 if i in main else prev.branch+1, i in m.ends,
                           boss=i == m.last and m.run.round % 5 == 0)
        if not room.hall:
            room.rules.roll()


def death(m, e):
    if e.room not in m.rooms or e.kind not in encounters.BASE or e.reborn:
        return
    room = m.rooms[e.room]
    rules = room.rules
    if "Explosive" in rules.mods:
        m.bursts.append((e.pos, .95))
    if rules.kind == "Graveyard" and not getattr(e, "returned", False):
        e.returned = True
        e.hp = e.maxhp * .5
        e.cast, e.stun, e.windup = "", 1.2, 0
        e.flash = 1
        return True
    rules.killed += 1
    if rules.extra and rules.killed * 2 >= rules.total:
        room.pending.extend(rules.extra)
        rules.extra.clear()
        room.delay = 1.5


def motion(m, p, d, dt):
    room = m.tiles.get(cell(p.pos))
    rules = room.rules if room and not room.rules.done else None
    p.gravity = bool(rules and "Gravity" in rules.mods)
    if rules and rules.kind == "Frozen":
        p.slide = getattr(p, "slide", 0) + (d-getattr(p, "slide", 0)) * (1-math.exp(-5*dt))
        return p.slide
    p.slide = 0
    return d / max(1, abs(d)) * .7 if rules and rules.kind == "Cursed" else d


def sacrifice(m, p):
    room = m.tiles.get(cell(p.pos))
    if not room or room.rules.kind != "Sacrifice" or not room.rewarded or room.rules.offered:
        return False
    z = complex(*room.bounds.center)
    if z in m.chests or abs(p.pos-z) > 1.2:
        return False
    if p.hp > 1:
        p.hp -= 1
        room.rules.offered = True
        m.spawn_chest(room)
    else:
        m.run.hint, m.run.hint_time = "Need more than 1 HP", 2
    return True


def seal(m, room, living, foes):
    r = m.run
    middle = complex(*room.bounds.center)
    m.sealed = room.number
    m.bars = {z for d in m.doors for z in d.tiles if z in r.g.floor
              and any(z+a in room.floor for a in (1, -1, 1j, -1j))}
    r.g.floor.difference_update(m.bars)
    r.g.landscape = None
    sites = room.floor - r.g.crates - room.thresholds - r.g.bombs.keys()
    for obj in [*living, *foes]:
        if cell(obj.pos) not in sites:
            obj.pos = min(sites, key=lambda z: abs(z-middle), default=middle)
        sites.discard(cell(obj.pos))


def hazards(m, room, players, dt):
    rules = room.rules
    t = rules.elapsed
    kind = rules.kind
    if kind not in ("Inferno", "Frozen", "Toxic"):
        return
    if t >= rules.next_mark:
        rules.next_mark = t + (2 if kind == "Inferno" else 3)
        sites = room.floor - room.thresholds - m.run.g.crates - rules.marks.keys()
        if kind == "Toxic" and rules.marks:
            edge = {z+d for z in rules.marks for d in (1, -1, 1j, -1j)}
            sites &= edge
        n = 9 if kind == "Inferno" else 3
        if len(rules.marks) < 40:
            for z in random.sample(list(sites), min(n, len(sites))):
                rules.marks[z] = t+1
    for z, start in list(rules.marks.items()):
        if t < start:
            continue
        if kind == "Frozen":
            if t > start+2.5:
                m.ice.discard(z)
                del rules.marks[z]
            elif all(abs(p.pos-z)>1 for p in players):
                m.ice.add(z)
        elif kind == "Inferno" and t > start+1:
            del rules.marks[z]
        else:
            for p in players:
                if cell(p.pos) == z:
                    m.run.hurt(p, .5 if kind == "Toxic" else 1)


def tick(m, living):
    r = m.run
    dt = r.delta
    for z, left in m.bursts:
        if left <= dt:
            for p in living:
                if abs(p.pos-z) < 1.65:
                    r.hurt(p)
    m.bursts = [(z, left-dt) for z, left in m.bursts if left > dt]
    for num in m.order:
        room = m.rooms[num]
        rules = room.rules
        if room.hall or rules.done:
            continue
        players = [p for p in living if cell(p.pos) in room.floor]
        foes = [e for e in r.foes if e.room == num and e.hp > 0]
        if not rules.started and players and not r.locked and not m.sealed:
            rules.started = True
            if rules.kind == "Survival" or (rules.kind == "Arena" and (foes or room.pending)):
                seal(m, room, living, foes)
        if not rules.started:
            continue
        rules.elapsed += dt
        if rules.kind == "Survival":
            if rules.elapsed >= 30:
                r.foes[:] = [e for e in r.foes if e.room != num]
                foes.clear()
                room.pending.clear()
                rules.extra.clear()
                rules.waves.clear()
                m.keys += 1
                rules.done = True
            elif rules.waves and rules.elapsed >= 6*(5-len(rules.waves)):
                room.pending.extend(rules.waves.pop(0))
                room.delay = 0
            r.hint, r.hint_time = f"Survive   {max(0, math.ceil(30-rules.elapsed))}s", .2
        if not foes and not room.pending and not room.reserve and not rules.waiting():
            rules.done = True
            m.ice.difference_update(rules.marks)
            rules.marks.clear()
            if num == m.sealed:
                r.g.floor.update(m.bars)
                r.g.landscape = None
                m.bars.clear()
                m.sealed = None
            continue
        hazards(m, room, players, dt)
        for e in foes:
            if "Regeneration" in rules.mods and not e.boss:
                e.hp = min(e.maxhp, e.hp + dt*e.maxhp*.01)
            if rules.kind == "Blood" and hasattr(e, "base_power"):
                e.power = e.base_power * (2-e.hp/e.maxhp)


def ground(m, s, xy):
    for num in m.order:
        rules = m.rooms[num].rules
        for z, start in rules.marks.items():
            x, y = xy(z)
            color = {"Toxic": "#8fda45", "Frozen": "#77cbff", "Inferno": "#ff653b"}[rules.kind]
            if rules.elapsed < start:
                pg.draw.rect(s, color, (x-28, y-28, 56, 56), 3, 5)
                pg.draw.circle(s, color, (x,y), round(25*(start-rules.elapsed)), 2)
            elif rules.kind == "Frozen":
                pg.draw.rect(s, color, (x-28,y-28,56,56), border_radius=8)
                pg.draw.line(s, "#efffff", (x-18,y+12), (x+12,y-18), 6)
            elif rules.kind == "Inferno":
                for i in (-16, 0, 16):
                    tip = y-12-round(14*math.sin(11*rules.elapsed+i))
                    pg.draw.polygon(s, color, [(x+i-12,y+23),(x+i,tip),(x+i+12,y+23)])
                pg.draw.circle(s, "#ffd35c", (x,y+12), 12)
            else:
                pg.draw.ellipse(s, "#517732", (x-29,y-24,58,48))
                for i in (-12, 0, 12):
                    pg.draw.circle(s, color, (x+i,y+round(10*math.sin(rules.elapsed*3+i))), 5, 2)
    for z, left in m.bursts:
        pg.draw.circle(s, "#ff674c", xy(z), 99, 3)
        pg.draw.circle(s, "#ffe686", xy(z), round(99*(1-left)), 3)


def threat_label(run):
    label = f"Base threat {encounters.grouped(run.threat)}"
    if not run.dimension:
        for p in run.alive():
            room = run.map.tiles.get(cell(p.pos))
            if room and not room.hall and not room.rules.done:
                return f"{label} ({encounters.grouped(room.budget)})"
    return label


def overlay(m, s, xy, font):
    party = m.run.alive()
    for z in m.bars:
        x, y = xy(z)
        for dx in (-20, 0, 20):
            pg.draw.line(s, "#ff8558", (x+dx,y-30), (x+dx,y+30), 7)
    for num in m.order:
        room = m.rooms[num]
        rules = room.rules
        if rules.kind == "Sacrifice" and room.rewarded and not rules.offered:
            z = complex(*room.bounds.center)
            if z not in m.chests:
                x,y = xy(z)
                pg.draw.circle(s, "#ff577a", (x,y), 38, 4)
                im = font(23).render("Bomb   /   Pay 1 HP for a chest", True, "#ffb8cb", "#261526")
                s.blit(im, im.get_rect(center=(x,y-52)))
    rooms = [m.tiles.get(cell(p.pos)) for p in party]
    if any(room and room.rules.kind == "Darkness" and not room.rules.done for room in rooms):
        shade = pg.Surface(s.get_size(), pg.SRCALPHA)
        shade.fill((5, 4, 17, 235))
        for p in party:
            pg.draw.circle(shade, (0,0,0,0), xy(p.pos), 200)
        s.blit(shade, (0,0))
    room = next((room for room in rooms if room and not room.hall and not room.rules.done), None)
    if room:
        rules = room.rules
        parts = [f"Depth {rules.depth}", *rules.mods]
        if rules.kind == "Survival":
            parts.append(f"{max(0,math.ceil(30-rules.elapsed))}s")
        im = font(23).render("   /   ".join(parts), True, DANGER[rules.danger], "#191521")
        s.blit(im, im.get_rect(midtop=(s.get_width()//2, 8)))
