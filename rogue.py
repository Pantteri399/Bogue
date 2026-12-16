"""The ascent. Coordinates are in world squares, with north at decreasing y."""

import math
import cmath
import forge
import alchemy
import advanced
import echo
import chambers
import trials
import ritual
import encounters
import tactics
from tactics import cell, unit
import heraldry
import vault
import dungeon
import random
from collections import Counter
from dataclasses import dataclass, field
import pygame as pg

DIR = (1, -1, 1j, -1j)
LOOT = {
    echo.SHARD: "#b98bff",
    "Coin": "#f6c859",
    "Blood": "#d34d48",
    "Bone": "#f7ecdb",
    "Artifact": "#b997ff",
}
HP = {
    echo.BOSS: 150,
    echo.GUARD: 100,
    "Mimic": 6,
    "Demon": 1,
    "Slime": 1,
    "Skeleton": 2,
    "Big Demon": 15,
}


XP = {
    echo.BOSS: 150,
    echo.GUARD: 60,
    "Mimic": 40,
    "Slime": 6,
    "Demon": 10,
    "Skeleton": 16,
    "Big Demon": 45,
}


HP[ritual.KIND] = 5
XP[ritual.KIND] = 45
HP.update({k: v[1] for k, v in encounters.CREATURES.items()})
HP.update({k: v[2] for k, v in encounters.BOSSES.items()})
XP.update({k: min(55, 6 + v * 2) for k, v in encounters.BASE.items() if k not in XP})
XP.update(dict.fromkeys(encounters.BOSSES, 60))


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
    cry: float = 0
    ranged: bool = False
    swing: float = 0
    slow: float = 0
    flash: float = 0
    rally: object = None
    replan: float = 0
    stride: float = 0
    rarity: str = "Gray"
    modifier: str = ""
    room: int = 0
    boss: bool = False

    def __post_init__(self):
        self.pool_speed = 1
        self.spawn_rarity = self.rarity
        tiers = encounters.TIERS
        if "Champion" in self.modifier and self.rarity in tiers[:-1]:
            self.rarity = tiers[tiers.index(self.rarity) + 1]
        self.attack_rate = encounters.attack_rate(self.rarity)
        self.stats = encounters.RARITIES[self.rarity]
        self.mods = tuple(filter(None, self.modifier.split("+")))
        effects = encounters.modifiers(self.modifier)
        self.echo = self.kind in encounters.BOSSES and not self.boss
        base = HP[self.kind] if not self.echo else min(9, max(3, HP[self.kind] * 0.45))
        self.hp = self.maxhp = (
            base * self.stats.health * math.prod(m.health for m in effects)
        )
        self.drops = self.stats.loot * math.prod(m.loot for m in effects)
        self.power = self.stats.damage * (
            2 if self.boss or self.kind == ritual.KIND else 1
        )
        self.phase = 1
        self.guards_due = 0
        self.rate = 1
        self.intro = 0
        self.awake = False
        self.last_health = self.trail_health = 1.0
        self.flash_until = self.trail_until = 0
        self.combo = []
        self.cast = ""
        self.mark = self.pos
        self.aura_time = 3
        self.reborn = self.revealed = self.pursuing = False
        self.trail = self.volley = self.rush = self.stun = self.heal = self.exposed = 0

    @property
    def radius(self):
        if self.kind == echo.GUARD:
            return 1.5
        if hasattr(self, "size"):
            return 0.9 * self.size
        return 0.9 if self.big else 0.75 if self.kind == "Mimic" else 0.3

    @property
    def big(self):
        return (
            self.kind in ("Big Demon", echo.BOSS, echo.GUARD)
            or self.kind in encounters.BOSSES
        )


@dataclass
class Explosion:
    build: object
    origin: complex
    cells: set
    expires: float
    hits: dict = field(default_factory=dict)


class Build:
    def __init__(self, g):
        self.g = g
        self.round = 0
        self.bag = Counter()
        self.ranks = Counter()
        self.level = 1
        self.xp = 0
        self.job = None
        self.void = False
        self.holy = False
        self.power = 1
        self.tempo = 0
        self.offers = []
        self.blessings = []
        self.pending_hp = 0
        self.combo = self.combo_time = 0
        self.stage = None
        self.choice = 0
        self.ready = False
        self.merchant = False
        self.free_items = set()
        self.refill_used = False
        self.bought_core = set()
        self.kills = 0
        self.axis = 0

    @property
    def sword_scale(self):
        return 1 + .10 * self.combo

    @property
    def level_scale(self):
        return 1.0103 ** (self.level - 1)

    @property
    def holy_demolitionist(self):
        return self.holy and self.job == "Demolitionist"

    @property
    def damage_scale(self):
        return self.power * self.level_scale * (1.75 if self.holy_demolitionist else 1)

    @property
    def threshold(self):
        return 20 + 5 * (self.level - 1)

    buy = forge.buy

    @property
    def mastery(self):
        return self.blessings.count("Mastery")

    @property
    def attack_bonus(self):
        return .3 * self.blessings.count("Haste")

    def credit_loot(self, item, amount):
        if item == "Point":
            self.bag[item] += amount
            return amount  # Points bypass material bonuses.
        gained = amount * (1 + .25 * self.blessings.count("Prosperity"))
        if item == "Coin":
            gained = math.ceil(gained)
        self.bag[item] += gained
        return gained

    def credit_coins(self, amount):
        return self.credit_loot("Coin", amount)

    def apply(self, p):
        self.maxhp = (
            5
            + 0.5 * self.ranks["Amber"]
            + (self.job == "Warden")
            + self.ranks["Bulwark"]
            + self.ranks["Heart iron"]
            + self.ranks["Vitality"]
            + 3 * self.blessings.count("Vigor")
        )
        charges = (3 if self.job == "Scout" else 1) + self.ranks["Dash charge"]
        p.dash_charges += charges - p.dash_max
        p.dash_max = charges
        cooldown = (3 - self.ranks["Dash cooldown"]) / (1 + self.attack_bonus)
        p.dash_recovery *= cooldown / p.dash_cooldown
        p.dash_cooldown = cooldown
        p.dash_range = 2 * (1, 1.25, 1.4)[self.ranks["Dash distance"]]
        p.capacity = 1 + (self.job == "Engineer") + self.ranks["Capacity"]
        if self.holy_demolitionist:
            p.capacity *= 2
        p.radius = (
            1
            + 0.5 * (self.job == "Demolitionist")
            + 0.25 * self.ranks["Blast size"]
        )
        p.speed = 0.16 / (
            1
            + 0.1 * (self.job in ("Knight", "Scout"))
            + 0.1 * self.ranks["Trail boots"]
            + 0.1 * self.ranks["Speed"]
            + 0.25 * self.blessings.count("Fleet")
        )


class Ascent(Build):
    def __init__(self, g, checkpoint=None):
        super().__init__(g)
        self.defeated = set()
        self.builds = [self] + [Build(g) for _ in g.seats[1:]]
        self.buttons = set()
        self.choosing_classes = False
        if checkpoint:
            import saves
            saves.restore(self, checkpoint)
        self.next_round(resuming=bool(checkpoint))
        if checkpoint:
            saves.resume(self, checkpoint)

    @property
    def threat(self):
        return encounters.threat(self.round, self.g.level)

    def gain(self, e):
        reward = XP[e.kind] * e.stats.loot
        self.popups.append((e.pos, reward, 1.0))
        for i, p in enumerate(self.g.players):
            b = p.build
            b.kills += 1
            if p.alive and b.ranks["Siphon"] and b.kills % 3 == 0:
                p.hp = min(b.maxhp, p.hp + 1)
            b.xp += round(reward * (1 + 0.25 * b.ranks["Scholar"]))
            while b.xp >= b.threshold:
                b.xp -= b.threshold
                b.level += 1
                b.bag["Point"] += 1
                self.hint = f"P{i + 1} level {b.level}   +1 point"
                self.hint_time = 1.5
                self.g.sound(1050)

    def line(self, a, b):
        n = max(1, math.ceil(abs(b - a) * 5))
        return all(self.clear(cell(a + (b - a) * j / n)) for j in range(1, n))

    def next_round(self, resuming=False):
        g = self.g
        self.round += 1
        g.mode = "Playing"
        g.bombs.clear()
        g.items.clear()
        g.fire.clear()
        g.time = 90
        g.landscape = None
        self.explosions = []
        self.fields = []
        self.graves = set()
        self.view = 15
        self.shake = 0
        self.devices = []
        self.beams = []
        self.firebolts = []
        self.throws = []
        self.waves = []
        self.cracked = set()
        self.loot = []
        self.orbits = []
        self.shots = []
        self.effects = []
        self.dimension = self.locked = None
        self.flood = set()
        self.portals = {}
        self.pools = []
        self.antidotes = []
        self.foes = []
        self.map = chambers.Chambers(self, Enemy)
        self.left = 0
        self.top = self.map.height - 15
        self.popups = []
        self.delta = 0
        self.elapsed = 0
        self.regen_seconds = 0
        self.hint = ""
        self.hint_time = 0
        g.players = g.players[: len(g.seats)]
        for i, p in enumerate(g.players):
            p.pos = complex((10, 8, 12, 6, 14)[i % 5], self.map.height - 3 - i // 5)
            b = p.build = self.builds[i]
            b.apply(p)
            p.dash_charges = p.dash_max
            p.dash_time = p.dash_recovery = 0
            if not resuming and b.ranks["Satchel"]:
                b.credit_loot("Blood", b.ranks["Satchel"])
            if not resuming and b.ranks["Transmute"]:
                b.credit_loot("Blood", 1)
            p.hp = (
                min(
                    b.maxhp,
                    getattr(p, "hp", 5)
                    + 1
                    + b.ranks["Distill"]
                    + b.ranks["Rations"]
                    + b.pending_hp,
                )
                if p.alive
                else 3 + b.pending_hp
            )
            p.cool = p.charge = p.slash = p.stride = p.immune = 0
            p.pool_buffs = set()
            p.pool_fraction = 0
            p.regen_remainder = 0
            p.build.tempo = 0
            p.build.power = 1
            p.stunned = 0
            p.chill = p.guard = p.sprint = 0
            b.pending_hp = 0
            b.combo = b.combo_time = 0
            p.return_swing = False
            p.swing_direction = 1
            p.sword_scale = 1
            p.ward = b.ranks["Bone ward"]
            p.revive = b.ranks["Second wind"]
            p.alive = True
        self.hint = f"Round {self.round}  /  Bomb the north wall"
        self.hint_time = 2

        if self.round > 1 and not resuming:
            import saves
            try:
                saves.save(self)
            except (OSError, ValueError) as exc:
                print("Autosave failed:", exc)
                self.hint = "Autosave failed. Try saving from Pause."
                self.hint_time = 5

    def clear(self, z):
        return z in self.g.floor and z not in self.g.crates

    def blast(self, z, r, owner=0):
        ranks = self.builds[owner].ranks
        # Quarter-square samples extend the visible tips and damage area together.
        cells = {z}
        directions = DIR + (
            (1 + 1j, 1 - 1j, -1 + 1j, -1 - 1j) if ranks["Starburst"] else ()
        )
        for d in directions:
            left = ranks["Pierce"]
            for j in range(1, math.ceil(r) + 1 + left):
                m = z + d * j
                if m not in self.g.floor:
                    if j <= r and not self.dimension:
                        for secret in self.map.vaults:
                            secret.breach(m)
                    break
                limit = r + ranks["Pierce"] - left
                if j > limit:
                    cells.add(z + d * limit)
                    break
                cells.add(m)
                if m in self.g.crates:
                    if not left:
                        break
                    left -= 1
        return cells

    def break_box(self, z, owner=None):
        if z in self.g.crates:
            mate = self.map.pairs.get(z)
            if mate is not None:
                self.g.crates.discard(mate)
                self.cracked.discard(mate)
            self.g.crates.remove(z)
            self.cracked.discard(z)
            if owner is not None and self.builds[owner].ranks["Excavator"] and random.random() < .1:
                self.loot.append((z, "Bone"))

    def bone_hit(self, z):
        if z in self.cracked or self.map.pairs.get(z) in self.cracked:
            self.break_box(z)
        else:
            self.cracked.add(z)

    def alive(self):
        return [p for p in self.g.players if p.alive]

    def hurt(self, p, amount=1, source=None):
        if p.alive and p.immune <= 0 and p.guard <= 0:
            if source and "Vampiric" in source.mods and source.hp > 0:
                source.hp = min(source.maxhp, source.hp + min(1, source.maxhp * 0.15))
                source.heal = 0.55
            if "Vapor" in p.pool_buffs:
                amount *= .8
            if p.build.power == 2:
                amount *= .25
            if (source and p.build.job == "Knight" and p.build.ranks["Close guard"]
                    and abs(source.pos - p.pos) <= 2):
                amount *= 0.7
            if "Resolve" in p.build.blessings:
                amount *= 0.8
            p.hp = max(0, round(p.hp - amount, 3))
            if not p.hp and p.revive:
                p.hp = 1
                p.revive = 0
            p.alive = p.hp > 0
            p.immune = (
                1.35 + 0.3 * p.build.ranks["Resilience"] + 0.5 * p.build.ranks["Grace"] + 0.25 * p.build.ranks["Plating"]
            )
            self.g.sound(165)

    def fits(self, e, z):
        half = e.radius - 0.00001
        for x in range(
            math.floor(z.real - half + 0.5), math.floor(z.real + half + 0.5) + 1
        ):
            for y in range(
                math.floor(z.imag - half + 0.5), math.floor(z.imag + half + 0.5) + 1
            ):
                m = complex(x, y)
                if m not in self.g.floor or (not self.dimension and m in self.map.ice) or (
                    not e.big and e.kind not in ("Bat", "Wisp") and m in self.g.crates
                ):
                    return False
        return True

    def visible(self, e, a, b):
        n = max(1, math.ceil(abs(b - a) * 10))
        return all(self.fits(e, a + (b - a) * j / n) for j in range(1, n + 1))

    def route(self, e, target):
        # Path nodes guide steering. Only slimes finish each grid step.
        if self.visible(e, e.pos, target):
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
            if self.visible(e, e.pos, best):
                return best
            best = parent[best]
        return start if abs(start - e.pos) > 0.01 else None

    def summon(self, boss):
        if not boss.boss or boss.room not in self.map.rooms:
            return False
        room = self.map.rooms[boss.room]
        price = encounters.BASE[room.add]
        limit = min(
            2,
            room.reserve // price,
            room.cap - sum(e.room == boss.room for e in self.foes),
        )
        if limit <= 0:
            return False
        # Flood from the caller so every reinforcement can physically reach it.
        q = [cell(boss.pos)]
        seen = set(q)
        count = 0

        for z in q:
            for d in DIR:
                m = z + d
                if m not in seen and m in room.floor and self.clear(m):
                    seen.add(m)
                    q.append(m)
        # Reserve waves must enter outside the camera.
        sites = [z for z in q if chambers.offscreen(self, z)]
        if room.add == "Slime":
            sites.sort(key=lambda z: abs(z - boss.pos))
        for z in sites:
            if (
                z not in room.floor
                or z in room.thresholds
                or z in self.g.bombs
                or z in self.g.fire
                or not self.clear(z)
            ):
                continue
            if any(abs(f.pos - z) < f.radius + 0.3 for f in self.foes):
                continue
            if any(abs(p.pos - z) < 3 for p in self.alive()) or abs(z - boss.pos) < (
                2 if room.add == "Slime" else 4
            ):
                continue
            self.foes.append(Enemy(room.add, z, rally=boss, room=boss.room))
            count += 1
            if count == limit:
                break
        if not count:
            return False
        room.reserve -= count * price
        self.hint = f"{room.add} wave!"
        self.hint_time = 2
        self.g.sound("roar")
        boss.cry = 0.95
        self.shake = 0.7
        return True

    def demon_guards(self, boss):
        room = self.map.rooms[boss.room]
        rarity = ("Red", "Orange", "Yellow", "Blue")[sum(
            self.threat >= n for n in (1000, 10000, 100000))]
        sites = [z + 0.5 + 0.5j for z in room.floor]
        random.shuffle(sites)
        for pos in sites:
            if sum(e.room == boss.room for e in self.foes) >= room.cap:
                break
            if not chambers.offscreen(self, pos, 1.5):
                continue
            tiles = {pos + dx + dy for dx in (-0.5, 0.5) for dy in (-0.5j, 0.5j)}
            if not tiles <= room.floor or any(
                not self.clear(z) or z in self.g.fire or z in self.g.bombs
                or z in room.thresholds for z in tiles
            ):
                continue
            if any(abs(p.pos - pos) < 3 for p in self.alive()):
                continue
            if any(abs(f.pos - pos) < f.radius + 1 for f in self.foes):
                continue
            self.foes.append(Enemy("Big Demon", pos, room=boss.room,
                                   rarity=rarity, cooldown=1, rally=boss))
            boss.guards_due -= 1
            if not boss.guards_due:
                break
        boss.guard_retry = self.elapsed + 0.5

    def slam(self, e):
        def inside(z):
            v = z - e.pos
            return abs(v) <= 2 and (v * e.facing.conjugate()).real >= 0

        for p in self.alive():
            if inside(p.pos):
                self.hurt(p, e.power if e.boss else 2 * e.power, e)
        for z in list(self.g.crates):
            if inside(z):
                self.break_box(z)
        self.effects.append((e.pos, e.facing, 0.36))
        self.g.sound("quake")
        self.shake = 0.26

    def update_enemy(self, e, dt):
        living = self.alive()
        if not living:
            return
        target = min(living, key=lambda p: abs(p.pos - e.pos))
        diff = target.pos - e.pos
        distance = abs(diff)
        if e.rally and (e.rally.hp <= 0 or abs(e.rally.pos - e.pos) < 2.3):
            e.rally = None
        if not self.dimension and any(v.state == "fight" for v in self.map.vaults) and e.kind != "Mimic":
            return
        if (
            not (
                self.locked
                or e.awake
                or e.pursuing
                or e.rally
                or e.cast
                or e.rush
                or e.volley
                or e.windup
            )
            and distance > 11
        ):
            return
        if e.boss and e.room in self.map.rooms and not self.locked and e.intro > 0:
            return
        if e.boss or e.kind == ritual.KIND:
            e.awake = True
            if e.phase == encounters.LAST_STAND and pg.mixer.get_init() and pg.mixer.music.get_busy():
                if int(self.elapsed * 3) != int((self.elapsed - dt) * 3):
                    self.g.sound(98 if int(self.elapsed * 3) % 2 else 73)
            if e.intro > 0:
                e.intro = max(0, e.intro - dt)
                return
            tactics.phase_change(self, e)
        e.slow -= dt
        e.swing -= dt
        e.wait -= dt
        e.cooldown -= dt * e.attack_rate
        e.flash -= dt
        if e.cast == "Merge":
            return advanced.merge(self, e, dt)
        if self.dimension and e.kind == echo.BOSS:
            return echo.attack(self, e, dt)
        if self.dimension and e.kind == echo.GUARD:
            return echo.sentry(self, e, target, dt)
        if e.kind == "Mimic":
            for secret in self.map.vaults:
                if secret.boss is e:
                    secret.attack(e, diff, dt)
            return
        if e.kind == ritual.KIND:
            ritual.attack(self, e, dt)
            return
        e.expert = self.g.level == 3
        if tactics.think(self, e, target, dt):
            return
        axe = e.kind in ("Big Demon", "The Enraged Demon")
        if axe:
            if e.cry > 0:
                e.cry -= dt
                return
            if e.guards_due and self.elapsed >= getattr(e, "guard_retry", 0):
                self.demon_guards(e)
            e.rate = (1, 1.5, 1.8, 1.8, 2.0)[e.phase - 1]
            if e.combo:
                tactics.start(e, e.combo.pop(0), target.pos, 0.48)
                return
            if e.windup:
                e.windup = max(0, e.windup - dt * e.attack_rate)
                if not e.windup:
                    e.swing = 0.33
                    self.slam(e)
                    if "Enraged" in e.mods:
                        self.fields.append(
                            tactics.Field("Fire", e.pos + e.facing, 0.9, 0.7, 1.5, e)
                        )
                    e.exposed = 1.3
                    e.cooldown = 1.7 / e.rate
                return
        e.replan -= dt
        if e.kind != "Slime" and e.replan <= 0 and e.pos.imag >= 1:
            e.goal = None
            e.replan = 0.15
        if e.goal is None:
            e.facing = unit(diff)
            if axe and e.cooldown <= 0 and distance <= 2:
                e.windup = 0.78 / e.rate
                self.hint = "Axe slam!"
                self.hint_time = e.windup
                return
            if e.kind == encounters.VORGRIM and e.cooldown <= 0 and distance <= 9:
                extra = 2 if self.g.level == 3 else 0
                if e.phase >= 3:
                    e.rays = tactics.fan(random.choice(DIR), 8 + extra, 270)
                    e.combo = ["Fireballs"] * (2 if e.phase == encounters.LAST_STAND else 1)
                else:
                    e.rays = tactics.fan(unit(diff), 3 + extra, 60 * e.phase)
                tactics.start(e, "Fireballs", target.pos, 1.1 / e.rate)
                return
            if e.kind == "Skeleton" and distance < 7 and e.cooldown <= 0:
                if all(cell(e.pos + diff * j / 24) in self.g.floor for j in range(25)):
                    if "Enraged" in e.mods:
                        tactics.start(e, "Flame shot", target.pos, 0.8)
                        return
                    tactics.shoot(self, e, e.facing, 5.1)
                    e.cooldown = 2.25
                    e.flash = 0.25
                    e.wait = 0.32
                    self.g.sound(370)
            if not e.big and distance < 0.91:
                if e.cooldown <= 0:
                    self.hurt(target, 1.5 * e.power, e)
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
            if e.kind == "Slime" and abs(d) > 1.35:
                e.goal = e.pos + unit(d) * 1.35
            if (
                e.kind == "Slime"
                and all(
                    not self.clear(cell(e.goal + s * unit(d) * 1j)) for s in (-1, 1)
                )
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
        }.get(e.kind, encounters.CREATURES.get(e.kind, (0, 0, 1.2))[2])
        step = (
            speed
            * e.stats.speed
            * (1.2 if "Enraged" in e.mods else 1)
            * dt
            * min(e.pool_speed, 0.55 if e.slow > 0 else 1)
            * (0.85, 1, 1.15, 1.15)[self.g.level]
            * (1.3 if e.kind == encounters.VORGRIM and e.phase >= 2 else 1)
        )
        dist = min(step, abs(e.goal - e.pos))
        move = unit(e.goal - e.pos) * dist
        for turn in (1, 0.6 + 0.8j, 0.6 - 0.8j):
            dest = e.pos + move * turn
            if not self.fits(e, dest):
                continue
            if any(
                other is not e
                and abs(dest - other.pos) < e.radius + other.radius
                and abs(dest - other.pos) <= abs(e.pos - other.pos)
                for other in self.foes
            ):
                continue
            e.pos = dest
            e.stride += dist * 5
            break
        else:
            e.goal = None
        if e.goal is None or abs(e.goal - e.pos) < 0.01:
            e.goal = None
            if e.kind == "Slime":
                e.wait = random.uniform(0.25, 0.55) / e.stats.speed
        if e.big:
            for z in list(self.g.crates):
                v = z - e.pos
                if abs(v.real) < 1.4 and abs(v.imag) < 1.4:
                    self.break_box(z)

    def tick(self, dt, moves):
        g = self.g
        self.delta = dt
        self.elapsed += dt
        # Apply whole tenths so HP rounding cannot amplify healing at high FPS.
        self.regen_seconds += dt
        ticks = math.floor(self.regen_seconds + 1e-9)
        if ticks:
            self.regen_seconds -= ticks
            for p in self.alive():
                if p.hp < p.build.maxhp:
                    # Carry fractions of a tenth until the HP setter can represent them.
                    bonus = p.regen_remainder
                    if p.build.ranks["Regrowth"]:
                        bonus += ticks * p.build.maxhp / 20
                    whole = math.floor(bonus + 1e-9)
                    p.hp = min(p.build.maxhp, p.hp + (ticks + whole) / 10)
                    p.regen_remainder = bonus - whole if p.hp < p.build.maxhp else 0
                else:
                    p.regen_remainder = 0
        self.shake = max(0, self.shake - dt)
        self.waves = [
            (z, d, t - dt, damage, source)
            for z, d, t, damage, source in self.waves
            if t > dt
        ]
        for z, d, t, damage, source in self.waves:
            head = z + d * (0.42 - t) * 14
            for p in self.alive():
                if abs(p.pos - head) < 0.84:
                    self.hurt(p, damage, source)
            for box in list(g.crates):
                if abs(box - head) < 0.84:
                    self.break_box(box)
        if not self.dimension and not self.map.sealed:
            advanced.seal(self)
        tactics.fields(self, dt)
        living = self.alive()
        for p in living:
            p.build.power = 1
            p.build.tempo = max(0, p.build.tempo - dt)
        for warden in living:
            if warden.build.ranks["Fighting Spirit"]:
                ally = min((q for q in living if q is not warden),
                           key=lambda q: abs(q.pos - warden.pos), default=warden)
                ally.build.power = 2
        alchemy.update(self, dt)
        forge.devices(self, dt)
        self.popups = [(z, n, t - dt) for z, n, t in self.popups if t > dt]
        self.hint_time -= dt
        self.effects = [(z, d, t - dt) for z, d, t in self.effects if t > dt]
        for i, p in enumerate(g.players):
            if not p.alive:
                continue
            p.immune -= dt
            old = p.pos
            d = moves.get(g.seats[i], 0)
            if not self.dimension:
                d = trials.motion(self.map, p, d, dt)
            else:
                p.gravity = False
            p.guard -= dt
            p.chill -= dt
            p.sprint -= dt
            p.stunned = max(0, p.stunned - dt)
            if cell(p.pos) in self.flood:
                p.chill = max(p.chill, 0.1)
            g.move_player(
                i,
                d,
                dt,
                (1.2 if "Quickening" in p.pool_buffs else 1) * (1.35 if p.build.power == 2 else 1) * (1.55 if p.sprint > 0 else 1) * (0.5 if p.chill > 0 else 1),
            )
            for e in self.foes:
                if (e.hp > 0 and e.cast not in ("Dig", "Leap", "Merge")
                        and abs(p.pos - e.pos) <= e.radius + .32):
                    self.hurt(p, 1.5 * e.power, e)
                    break
            travel = p.pos - old
            if travel:
                p.facing = unit(travel)
            p.stride = p.stride + abs(travel) * math.pi if travel else 0
            forge.action(self, p, dt, not p.stunned and g.seats[i] in self.buttons)
            if not p.build.ranks["Blast guard"] and any(
                abs(p.pos - z) < 0.66 or abs(old - z) < 0.66 for z in g.fire
            ):
                self.hurt(p)
        for e in self.foes[:]:
            if getattr(e, "retired", False):
                continue
            e.immune -= dt
            for blast in self.explosions:
                if e.hp <= 0 or id(e) in blast.hits:
                    continue
                if any(abs(z - e.pos) < 0.5 + e.radius for z in blast.cells):
                    if forge.bomb_hit(self, blast.build, e, blast.origin):
                        blast.hits[id(e)] = e
                        e.immune = max(e.immune, g.time - blast.expires)
            if e.hp <= 0:
                if not self.dimension and trials.death(self.map, e):
                    continue
                self.foes.remove(e)
                if hasattr(e, "family") and e is not e.family[0]:
                    continue
                if e.kind == echo.BOSS:
                    self.loot.append((e.pos, echo.SHARD))
                    self.hint, self.hint_time = "Clear guards and collect the Void Shard", 6
                    self.shots.clear()
                    self.fields.clear()
                    self.gain(e)
                    continue
                if (
                    e.boss
                    and e.kind in encounters.BOSSES
                    and self.round == encounters.BOSSES[e.kind][0]
                ):
                    self.defeated.add(e.kind)
                if e.kind in ("Shield Skeleton", "Skeleton") and not e.reborn and cell(e.pos) not in self.map.secret_tiles:
                    self.graves.add(cell(e.pos))
                if e.reborn:
                    continue
                self.gain(e)
                room = self.map.rooms.get(e.room)
                if e.boss and room and room.reserve:
                    room.pending.extend(
                        [encounters.Spawn(room.add)]
                        * (room.reserve // encounters.BASE[room.add])
                    )
                    room.reserve = 0
                if not self.clear(cell(e.pos)):
                    e.pos = min(g.floor - g.crates, key=lambda m: abs(m - e.pos))
                if getattr(e, "key", False):
                    self.loot.extend([(e.pos, "Key")] * e.key)
                    self.hint = "Two keys dropped!" if e.key == 2 else "Key dropped!"
                    e.key = 0
                    self.hint_time = 2
                loot = {
                    "Skeleton": "Bone",
                    "Demon": "Blood",
                    "Big Demon": "Blood",
                }.get(e.kind)
                if e.kind in encounters.CREATURES:
                    loot = (
                        "Bone"
                        if e.kind in ("Shield Skeleton", "Necromancer")
                        else "Blood"
                    )
                if e.kind == ritual.KIND:
                    self.loot.append((e.pos, ritual.CRUCIFIX))
                    if e.stats.cost >= encounters.RARITIES["Orange"].cost:
                        self.portals[e.pos] = e.rarity
                        self.hint, self.hint_time = (
                            "Void portal / press Bomb to enter",
                            5,
                        )
                if e.kind in encounters.BOSSES or e.kind == ritual.KIND:
                    loot = "Blood"
                if e.boss and room and random.random() < .25:
                    site = min(room.floor - g.crates - self.map.chests.keys() - {complex(*room.bounds.center)},
                               key=lambda z: abs(z - e.pos), default=None)
                    if site is not None:
                        self.map.chests[site] = e.room
                if loot == "Blood" and random.random() >= .1:
                    loot = None
                if loot:
                    self.loot.extend([(e.pos, loot)] * encounters.loot_count(e.drops, g.level))
                continue
            if self.map.gate not in g.crates:
                self.update_enemy(e, dt)
        if self.map.gate not in g.crates:
            chambers.reveal_stragglers(self)
        shots = []
        for z, v, t, damage, source in self.shots:
            z += v * dt
            m = cell(z)
            if (
                m in g.fire
                and (not source or source.kind != "Wisp")
                and any(x.build.ranks["Shatter"] and m in x.cells for x in self.explosions)
            ):
                continue
            ball = damage is advanced.SlimeShot.BALL
            if ball and m not in g.floor:
                advanced.rebound(shots, source, z - v * dt)
                continue
            if m not in g.floor or t <= dt:
                if source and "Armored" in source.mods:
                    source.exposed = 1.6
                continue
            if m in g.crates:
                if source and "Armored" in source.mods:
                    source.exposed = 1.6
                if not source or source.kind != "Wisp":
                    self.bone_hit(m)
                continue
            for p in self.alive():
                large = source and source.kind == encounters.VORGRIM and source.phase >= 3
                if abs(z - p.pos) < (1.3 if ball else 0.65 if large else 0.5):
                    if p.ward and (not source or source.kind != "Wisp"):
                        p.ward = False
                    else:
                        if isinstance(damage, advanced.SlimeShot):
                            damage = damage.value * source.power
                        self.hurt(p, damage, source)
                    break
            else:
                shots.append((z, v, t - dt, damage, source))
        self.shots = shots
        living = self.alive()
        ground, self.loot = self.loot, []
        for z, item in ground:
            picker = min(
                (
                    p
                    for p in living
                    if abs(p.pos - z)
                    < 0.76
                    + (p.build.job == "Scout")
                    + p.build.ranks["Far sight"]
                    + 0.5 * p.build.ranks["Compass"]
                    + 2 * p.build.ranks["Loot Magnet"]
                ),
                key=lambda p: abs(p.pos - z),
                default=None,
            )
            if picker:
                self.orbits.append((z, item, picker, 0, random.uniform(.5, 1)))
            else:
                self.loot.append((z, item))
        pending, self.orbits = self.orbits, []
        for z, item, picker, age, laps in pending:
            age += dt
            if not picker.alive:
                self.loot.append((z, item))
                continue
            if age < .5:
                self.orbits.append((z, item, picker, age, laps))
                continue
            b = picker.build
            if item == echo.SHARD:
                if any(e.hp > 0 for e in self.foes):
                    self.loot.append((z, item))
                    continue
                b.void = b.holy = True
                b.apply(picker)
                self.hint, self.hint_time = "Void Shard / double Crucifix bonus", 3
                self.dimension.leave(self)
                break
            if item == ritual.CRUCIFIX:
                if b.holy:
                    b.credit_loot("Crucifix", 1)
                    g.sound("forge")
                    continue
                b.holy = True
                b.apply(picker)
                self.hint = (
                    f"P{self.builds.index(b)+1} Holy Ascension +{forge.bonus(self,b)}"
                )
                self.hint_time = 3
                g.sound("forge")
                continue
            if item == "Key":
                self.map.keys += 1
                self.hint = "Key collected"
                self.hint_time = 1.5
                g.sound("forge")
                continue
            b.credit_loot(item, 1)
            g.sound(1050)
        if not living:
            g.mode = "Finished"
            g.result = "Run over"
            g.sound(145)
        else:
            if not self.dimension:
                self.follow_party()
                self.map.process(living)

    def visible_loot(self):
        yield from self.loot
        for z, item, player, age, laps in self.orbits:
            delta = z - player.pos
            turn = max(0, (age - .14) / .36)
            radius = .8 * min(1, (1 - turn) * 4)
            offset = cmath.rect(radius, cmath.phase(delta) + math.tau * laps * turn)
            yield z + (player.pos + offset - z) * min(1, age / .14), item

    def fits_camera(self, player, dest):
        # Keep a sprite margin at both edges of the moving viewport.
        return all(
            abs(dest.real - other.pos.real) <= 19.8
            and abs(dest.imag - other.pos.imag) <= self.view - 1.6
            for other in self.alive()
            if other is not player
        )

    def follow_party(self):
        if self.dimension:
            return
        positions = [p.pos for p in self.alive()]
        xs = [z.real for z in positions]
        ys = [z.imag for z in positions]
        self.left = max(
            self.map.left - 0.5,
            min(self.map.right - 20.5, (min(xs) + max(xs) - 20) / 2),
        )
        self.top = max(
            0,
            min(
                self.map.height - self.view + 0.5,
                (min(ys) + max(ys) + 1 - self.view) / 2,
            ),
        )

    def paint(self, s, xy, font):
        dark = "#242427"

        def label(z, msg, color):
            x, y = xy(z)
            im = font(25).render(msg, True, color)
            s.blit(im, im.get_rect(center=(x, y)))

        for z in self.cracked:
            x, y = xy(z)
            pg.draw.lines(
                s,
                dark,
                False,
                [(x - 9, y - 25), (x + 6, y - 9), (x - 6, y + 4), (x + 11, y + 25)],
                5,
            )
        for z, item in self.visible_loot():
            if item == echo.SHARD:
                label(z - 1j, "VOID SHARD", "#d9baff")
            if item in ("Key", ritual.CRUCIFIX):
                continue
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
        for z in self.portals:
            label(z - 1j, "BOMB / ENTER VOID", "#ddbbff")
        for z, v, _, damage, source in self.shots:
            if isinstance(damage, advanced.SlimeShot):
                rad = 60 if damage is advanced.SlimeShot.BALL else 15
                pg.draw.circle(s, "#5d9d4c", xy(z), rad)
                pg.draw.circle(s, "#d4ff86", xy(z), rad, 4)
                pg.draw.circle(
                    s, "#dcffa5", xy(z - (0.28 + 0.28j) * rad / 60), rad // 5
                )
                continue
            kind = source.kind if source else None
            if kind == "Skeleton":
                bone(s, *xy(z), self.elapsed * 10)
            elif kind == encounters.VORGRIM:
                if source.phase >= 3:
                    pg.draw.circle(s, "#ea4026", xy(z), 19)
                for offset, radius, col in (
                    (0.07, 8, "#cc462b"),
                    (0.03, 12, "#ff852c"),
                    (0, 8, "#fff398"),
                ):
                    pg.draw.circle(s, col, xy(z - offset * v), radius)
            else:
                heraldry.projectile(s, xy(z), kind, v)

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
        forge.paint(self, s, xy)
        heraldry.tells(self, s, xy)
        dungeon.boss_cues(self, s, xy)
        for e in self.foes:
            if e.windup and not e.ranged:
                arc(e.pos, e.facing, "#ff754c", 4)
            x, y = xy(e.pos)
            if -100 < y < s.get_height() + 100:
                if e.phase == encounters.LAST_STAND:
                    pg.draw.circle(s, "#ff5145", (x, y), 35 + round(7*math.sin(10*self.elapsed)), 3)
                heraldry.aura(s, x, y, e, self.elapsed)
                if e.cast in ("Leap", "Merge"):
                    x, y = xy(e.mark + (e.pos - e.mark) * e.timer / e.duration)
                    y -= round(85 * math.sin(math.pi * e.timer / e.duration))
                if e.cast != "Dig":
                    canvas = s
                    if (
                        e.rarity == "Purple"
                        or e.rarity in encounters.STRIPES
                        or hasattr(e, "size")
                    ):
                        center = x, y
                        canvas = pg.Surface((320, 320), pg.SRCALPHA)
                        x = y = 160
                    if (
                        e.kind in encounters.CREATURES or e.kind in encounters.BOSSES
                    ) and e.kind != "The Enraged Demon":
                        heraldry.creature(canvas, x, y, e, self.elapsed)
                    else:
                        enemy_sprite(canvas, x, y, e, self.elapsed)
                    if canvas is not s:
                        if e.rarity in encounters.STRIPES and e.kind != echo.BOSS:
                            heraldry.stripes(canvas, e)
                        side = round(
                            320
                            * getattr(e, "size", 1.25 if e.rarity == "Purple" else 1)
                        )
                        sprite = pg.transform.scale(canvas, (side, side))
                        s.blit(sprite, sprite.get_rect(center=center))

        for z, n, t in self.popups:
            label(z - (1.4 - t) * 1j, f"+{n} XP", "#fff3ba")
        for p in self.alive():
            if p.stunned:
                label(p.pos - 1j, "STUNNED", "#ffe29a")
            if p.build.power == 2:
                pg.draw.circle(s, "#448aff", xy(p.pos), 44, 4)
                label(p.pos - 1.15j, "Fighting Spirit", "#83bbff")
            if p.build.tempo > 0:
                pg.draw.circle(s, "#ffb53d", xy(p.pos), 33, 2)
            if p.guard > 0:
                pg.draw.circle(
                    s, "#ffe875" if p.build.holy else "#8fffff", xy(p.pos), 38, 4
                )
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
    if e.kind in (echo.BOSS, echo.GUARD):
        return echo.sprite(s, x, y, e, t)
    if e.kind == ritual.KIND:
        ritual.sprite(s, x, y, t, e)
        return
    if e.kind == "Mimic":
        vault.sprite(s, x, y, e)
        return
    big = e.big
    k = 2 if big else 1
    dark = "#26262b"
    base = e.stats.color if e.immune <= 0 else "#fff4d7"
    light = "#dadbd5"
    if e.cry > 0:
        y -= round(11 * math.sin(3.3 * e.cry))
    angle = e.stride + 0.35 * math.sin(t * 4)
    pg.draw.ellipse(s, "#504d42", (x - 23 * k, y + 10 * k, 46 * k, 14 * k))
    if e.kind != "Slime":
        y -= round(3 * k * abs(math.sin(angle)))
        if e.flash > 0:
            x += round(9 * e.facing.real)
            y += round(9 * e.facing.imag)
    if e.kind == "Slime":
        jump = (
            math.sin(math.pi * min(1, abs(e.goal - e.pos) / 1.35))
            if e.goal is not None
            else 0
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
            s,
            dark,
            (
                x - 11 * k,
                y + 4 * k,
                22 * k,
                (17 if e.cry > 0 else 14 if e.flash > 0 else 8) * k,
            ),
        )
        for j in (-1, 1):
            poly(light, [(j * 9, 4), (j * 4, 4), (j * 7, 12)])
            poly(dark, [(j * 2, -6), (j * 18, -15), (j * 14, -7), (j * 3, -2)])
        if e.kind == "Demon" and getattr(e, "expert", False):
            for hand in (-1, 1):
                angle = hand * (1.1 - max(0, e.swing) * 6)
                tip = complex(x, y) + 39 * e.facing * complex(math.cos(angle), math.sin(angle))
                end = round(tip.real), round(tip.imag)
                pg.draw.line(s, "#bd834a", (x + hand * 15, y + 9), end, 5)
                pg.draw.polygon(s, light, [end, (end[0]+hand*10,end[1]-9),
                                          (end[0]+hand*10,end[1]+9)])
        if big:
            side = 1 if e.facing.real >= 0 else -1
            tilt = -0.7 if e.cry > 0 else (0.18 if e.windup else 1.0)
            if e.swing > 0:
                tilt = 0.2 + 2.2 * math.sin((0.33 - e.swing) * 6)
            elif e.windup:
                tilt = 0.12 + 0.76 * e.windup
            v = complex(side * math.sin(tilt), -math.cos(tilt))
            pivot = complex(x + side * 32, y + 18)

            def point(a, b):
                z = pivot + v * (a + b * 1j)
                return round(z.real), round(z.imag)

            pg.draw.line(s, "#291c1a", point(-12, 0), point(87, 0), 13)
            pg.draw.line(s, "#ae7343", point(-12, 0), point(87, 0), 6)
            for color, w in ((dark, 30), ("#b6c6d1", 25)):
                pg.draw.polygon(
                    s,
                    color,
                    [
                        point(74, -w),
                        point(90, -w),
                        point(83, 0),
                        point(90, w),
                        point(55, w),
                        point(67, 0),
                    ],
                )

    for j in (-1, 1):
        center = (x + j * 8 * k, y - 3 * k)
        pg.draw.circle(s, dark, center, 5 * k)
        pg.draw.circle(s, "#ff4f2c" if big else "#ffcf74", center, 3 * k)
        if big:
            pg.draw.circle(s, "#fff8bc", center, 2)


def bars(s, g, xy, colors, scale=1):
    def bar(z, f, w, col, up):
        x, y = xy(z)
        y -= round(up * scale)
        pg.draw.rect(s, "#17141d", (x - w // 2 - 2, y - 2, w + 4, 11), border_radius=3)
        pg.draw.rect(s, "#4e3034", (x - w // 2, y, w, 7))
        pg.draw.rect(s, col, (x - w // 2, y, max(1, round(w * f)), 7))

    for e in g.run.foes:
        x, y = xy(e.pos)
        y -= round((81 if e.radius > 0.6 else 48) * scale)
        if not (0 <= y <= s.get_height() and -50 <= x <= s.get_width() + 50):
            continue
        if e.kind == "Mimicling" and not e.revealed:
            continue
        heraldry.tags(s, x, y, e)
        if e.boss or e.kind == ritual.KIND:
            continue
        bar(
            e.pos,
            e.hp / e.maxhp,
            106 if e.big else 52,
            e.stats.color,
            81 if e.radius > 0.6 else 48,
        )
    for i, p in enumerate(g.players):
        if p.alive:
            bar(p.pos, p.hp / p.build.maxhp, 49, colors[i], 65 if p.build.holy else 53)


def boss_bars(s, run, font):
    active = [
        e
        for e in run.foes
        if e.awake and e.hp > 0 and (not hasattr(e, "family") or e is e.family[0])
    ]
    for index, e in enumerate(active):
        title, color = encounters.TITLES[e.kind]
        if e.kind in encounters.BOSSES:
            color = e.stats.color
            title += f"  /  {e.rarity}"
        y = 5 + index * 46
        now = run.elapsed
        last = e.phase == encounters.LAST_STAND
        pulse = last and math.sin(10 * now) > 0
        edge = "white" if now < e.flash_until else "#ff5049" if pulse else color
        pg.draw.rect(s, "#17141d", (208, y, 524, 44))
        name = font(24).render(title, True, "#ff665c" if pulse else "white")
        s.blit(name, name.get_rect(center=(470, y + 13)))
        pg.draw.rect(s, edge, (219, y + 25, 502, 15), 2)
        fraction = min(1, e.hp / e.maxhp)
        if fraction < e.last_health:
            e.trail_health = e.last_health
            e.trail_until = now + 0.4
        e.last_health = fraction
        fade = max(0, (e.trail_until - now) / 0.4)
        width = round(496 * fraction)
        trail = round(496 * (fraction + fade * (e.trail_health - fraction)))
        pg.draw.rect(s, "white", (222, y + 28, trail, 9))
        pg.draw.rect(s, color, (222, y + 28, width, 9))
        for x in (216, 724):
            pg.draw.polygon(s, edge, [(x-6,y+32), (x,y+23), (x+6,y+32), (x,y+41)])
            side = -1 if x < 470 else 1
            if e.kind == encounters.VORGRIM:
                pg.draw.polygon(s, edge, [(x, y+34), (x+side*10, y+28), (x+side*14, y+13), (x+side*4, y+25)])
            elif e.kind == "Slime King":
                pg.draw.circle(s, edge, (x, y+40), 4)
            elif e.kind == "Bone Emperor":
                pg.draw.circle(s, edge, (x, y+30), 8)
                for dx in (-3, 3):
                    pg.draw.circle(s, "#17141d", (x+dx, y+30), 2)
            elif e.kind == "The Forgotten Knight":
                pg.draw.lines(s, edge, False, [(x+i*4, y+18+7*(i%2)) for i in range(-2,3)], 3)
            elif e.kind == "Dungeon Heart":
                pg.draw.circle(s, edge, (x, y+32), 9 + round(2*math.sin(7*now)), 2)
            elif e.kind == "The Abyss Lord":
                pg.draw.ellipse(s, edge, (x-10, y+26, 20, 12))
                pg.draw.ellipse(s, "#17141d", (x-2, y+27, 4, 10))
            else:
                for dy in (0, 5, 10):
                    pg.draw.line(s, edge, (x,y+30+dy), (x+side*(18-dy),y+18+dy), 3)
        if e.intro:
            if e.kind == ritual.KIND:
                color = pg.Color("#ffd95c").lerp(pg.Color("#a677cb"), 1 - e.intro/2)
            banner = font(40).render(title, True, color, "#17141d")
            s.blit(banner, banner.get_rect(center=(470, 320 + index*42)))
