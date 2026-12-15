"""Alchemist pools use whole damage ticks and carry fractional healing."""
from dataclasses import dataclass
from functools import lru_cache
import math
import pygame as pg
import encounters
import tactics

# Name, effect, maximum rank, base price.
GEAR = [
    ("Potency", "Double poison damage each rank. Changes pool color.", 8, {"Coin": 6}),
    ("Spillover", "Create two extra pools of radius 1", 1, {"Coin": 6}),
    ("Rapid reaction", "Five poison ticks per second instead of three", 1, {"Blood": 2}),
    ("Stabilizer", "Pools last 1 second longer", 3, {"Coin": 4}),
    ("Quickening", "Allies in poison move 20% faster", 1, {"Coin": 5}),
    ("Panacea", "Active healing lasts 2 seconds longer", 1, {"Bone": 2}),
    ("Reflux", "Reduce healing cooldown by 2 seconds", 2, {"Coin": 6}),
    ("Corrosion", "Poison deals 50% more damage to bosses and champions", 1, {"Blood": 2}),
    ("Concentrate", "Double damage inside the inner half of each pool", 1, {"Coin": 7}),
    ("Vapor", "Allies in poison take 20% less damage", 1, {"Bone": 3}),
    ("Accelerant", "Allies in poison recover abilities 25% faster", 1, {"Coin": 5}),
    ("Execute", "Double poison damage below 25% enemy HP", 1, {"Blood": 3}),
]
COLORS = ("#8ad942", "#25dfa2", "#2eddeb", "#619aff", "#b487ff",
          "#ef6ed7", "#ff576d", "#ff983b", "#ffe34a")


@dataclass
class Pool:
    owner: object
    pos: complex
    radius: float
    life: float
    progress: float = 0


def ticks(b):
    return 5 if b.ranks["Rapid reaction"] else 3


def damage(r, b):
    from forge import bonus
    return (2 ** min(8, b.ranks["Potency"]) +
            (bonus(r, b) + b.blessings.count("Might")) / 3) * b.power


def spill(r, b, pos, radius):
    life = 4 + b.mastery + b.ranks["Stabilizer"]
    radius *= .75 if b.holy else 1
    r.pools.append(Pool(b, pos, radius, life))
    if b.ranks["Spillover"]:
        # Prefer opposite sides, rotating around obstacles.
        axis = max((1, 1j, .707+.707j, .707-.707j),
                   key=lambda a: sum(r.clear(tactics.cell(pos+a*radius*j)) for j in (-1, 1)))
        for sign in (-1, 1):
            z = pos + axis * radius * sign
            if not r.clear(tactics.cell(z)):
                z = pos + axis * sign * .4
            r.pools.append(Pool(b, z, 1, life))


def activate(r, b):
    rate = 1 if b.holy else .5
    duration = 4 + 2 * b.ranks["Panacea"]
    r.antidotes.append((rate, duration))


def immune(e):
    return e.boss or e.kind in encounters.BOSSES or "Champion" in e.mods or e.kind == "Thamiel"


def update(r, dt):
    allies = r.alive()
    for p in allies:
        p.pool_buffs = set()
    for e in r.foes:
        e.pool_speed = 1
    for pool in r.pools:
        b = pool.owner
        k = b.ranks
        frequency = ticks(b)
        start = pool.progress
        pool.progress += min(dt, pool.life) * frequency
        count = math.floor(pool.progress + 1e-9)
        pool.progress -= count
        pool.life -= dt
        base = damage(r, b)
        for e in r.foes:
            distance = abs(e.pos - pool.pos)
            if distance > pool.radius or e.hp <= 0:
                continue
            elite = immune(e)
            if not elite:
                e.pool_speed = min(e.pool_speed, .5 if b.holy else .7)
            power = base * (1.5 if elite and k["Corrosion"] else 1)
            if k["Concentrate"] and distance <= pool.radius / 2:
                power *= 2
            for _ in range(count):
                if e.hp <= 0:
                    break
                execute = k["Execute"] and e.hp < e.maxhp / 4
                tactics.hit(e, power * (2 if execute else 1), pool.pos)
        for p in allies:
            if abs(p.pos - pool.pos) > pool.radius:
                continue
            p.pool_buffs.update(name for name in ("Quickening", "Vapor", "Accelerant") if k[name])
            for i in range(count):
                at = (i + 1 - start) / frequency
                rate = max((rate for rate, left in r.antidotes if left + 1e-9 >= at),
                           default=0)
                heal = base * max(rate, .5 if b.void else 0)
                if heal and p.hp < p.build.maxhp:
                    total = p.pool_fraction + heal
                    whole = math.floor(total * 10 + 1e-8) / 10
                    p.hp = min(p.build.maxhp, p.hp + whole)
                    p.pool_fraction = total - whole if p.hp < p.build.maxhp else 0
    r.pools[:] = [pool for pool in r.pools if pool.life > 1e-9]
    r.antidotes[:] = [(rate, t-dt) for rate, t in r.antidotes if t > dt]


@lru_cache(maxsize=48)
def texture(radius, rank, void):
    tile = pg.Surface((2*radius+2, 2*radius+2), pg.SRCALPHA)
    center = (radius+1, radius+1)
    color = pg.Color(COLORS[rank])
    fill = color.lerp("#100920", .68) if void else color
    pg.draw.circle(tile, (*fill[:3], 175 if void else 86), center, radius)
    pg.draw.circle(tile, (*color[:3], 215), center, radius, 3)
    pg.draw.circle(tile, (*color[:3], 90), center, radius-6, 2)
    return tile


def paint(r, s, xy):
    for pool in r.pools:
        b = pool.owner
        radius = round(pool.radius * 60)
        center = xy(pool.pos)
        rank = min(8, b.ranks["Potency"])
        tile = texture(radius, rank, b.void)
        s.blit(tile, tile.get_rect(center=center))
        for i in range(8):
            angle = i * 2.4 + r.elapsed * .35
            d = radius * (.22 + .08*i)
            x = center[0] + round(math.cos(angle)*d)
            y = center[1] + round(math.sin(angle)*d)
            pg.draw.circle(s, COLORS[rank], (x,y), 4+int(2*math.sin(4*r.elapsed+i)), 2)
        if r.antidotes or b.void:
            x,y = center
            pg.draw.line(s, "#bbffdb", (x-8,y), (x+8,y), 5)
            pg.draw.line(s, "#bbffdb", (x,y-8), (x,y+8), 5)


def flask(s, x, y, b, left):
    """Draw a corked flask on the ordinary bomb timer."""
    ink = "#161324"
    glass = "#b5e5ea"
    color = pg.Color(COLORS[min(8, b.ranks["Potency"])])
    fill = color.lerp("#100920", .64 if b.void else .18)
    pulse = math.sin(35 * left)
    pg.draw.ellipse(s, "#21192a", (x-23, y+18, 46, 11))
    if left < .7:
        pg.draw.circle(s, "#ff6d39", (x,y+5), 27+round(2*pulse), 3)
    pg.draw.lines(s, ink, False, [(x,y-21),(x+8,y-28),(x+16,y-24)], 5)
    pg.draw.lines(s, "#d9954a", False, [(x,y-21),(x+8,y-28),(x+16,y-24)], 2)
    pg.draw.circle(s, "#ff7934", (x+16,y-24), 5+round(pulse))
    pg.draw.circle(s, "#fff39b", (x+16,y-24), 3)
    pg.draw.rect(s, ink, (x-9,y-27,18,18), border_radius=3)
    pg.draw.rect(s, "#cd8748", (x-6,y-24,12,8))
    pg.draw.rect(s, ink, (x-11,y-20,22,10), border_radius=3)
    pg.draw.rect(s, glass, (x-8,y-17,16,5))
    pg.draw.circle(s, ink, (x,y+6), 22)
    pg.draw.circle(s, glass, (x,y+6), 19)
    pg.draw.circle(s, "#253148", (x,y+6), 16)
    wave = round(2*math.sin(9*left))
    pg.draw.polygon(s, fill, [(x-16,y+5+wave),(x+16,y+5-wave),
                              (x+14,y+14),(x+8,y+20),(x,y+22),(x-8,y+20),(x-14,y+14)])
    pg.draw.line(s, color, (x-15,y+5+wave), (x+15,y+5-wave), 4)
    for i, dx in enumerate((-7,2,8)):
        pg.draw.circle(s, color, (x+dx,y+16-int((left*13+i*4)%10)), 2)
    pg.draw.line(s, "white", (x-13,y+1), (x-8,y-5), 3)
