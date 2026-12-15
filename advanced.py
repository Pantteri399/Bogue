"""Sealed encounters and the shared health of the slime sovereign."""

import cmath
import math
from copy import copy
from enum import Enum

import pygame as pg

import encounters


KING = "Slime King"


class SlimeShot(Enum):
    # Relative to the King's attack power. Numeric damage can equal 3 or 5.
    BALL = 1.25
    SPLIT = 0.75


def twins(room, boss):
    boss.maxhp *= 2
    boss.hp = boss.maxhp
    boss.pos -= 1
    twin = copy(boss)
    twin.pos += 2
    twin.cooldown = 0.65
    twin.combo = []
    boss.family = twin.family = [boss, twin]
    room.guards.append(twin)


def seal(r):
    from tactics import cell

    if r.locked:
        if not any(e.boss and e.hp > 0 for e in r.foes):
            r.g.floor.update(r.gates)
            r.g.landscape = r.locked = None
            r.flood = set()
        return
    for boss in r.foes:
        if not boss.boss or boss.room not in r.map.rooms:
            continue
        room = r.map.rooms[boss.room]
        if boss.hp <= 0:
            continue
        if room.seal_at is not None:
            remaining = room.seal_at - r.elapsed
            if remaining > 0:
                r.hint = f"Party gathers in {math.ceil(remaining)}s"
                r.hint_time = 0.25
                continue
            room.seal_at = None
        elif not any(cell(p.pos) in room.floor for p in r.alive()):
            continue
        r.locked = boss.room
        r.gates = {
            z
            for d in r.map.doors
            for z in d.tiles
            if z in r.g.floor and any(z + a in room.floor for a in (1, -1, 1j, -1j))
        }
        r.g.floor.difference_update(r.gates)
        r.g.landscape = None
        sites = room.floor - r.g.crates - r.g.bombs.keys()
        center = complex(*room.bounds.center)
        used = [
            obj.pos
            for obj in [*r.alive(), *r.foes]
            if cell(obj.pos) in room.floor - room.thresholds
        ]
        for obj in [*r.alive(), *r.foes]:
            if cell(obj.pos) not in room.floor or cell(obj.pos) in room.thresholds:
                if hasattr(obj, "kind"):
                    obj.goal = None
                    obj.cast = ""
                    obj.rush = 0
                    target = center - 4j
                else:
                    target = center + 5j
                    obj.immune = max(obj.immune, 1)
                obj.pos = min(
                    (
                        z
                        for z in sites
                        if all(abs(z - p) >= 2 for p in used)
                        and (not hasattr(obj, "kind") or r.fits(obj, z))
                    ),
                    key=lambda z: abs(z - target),
                    default=center,
                )
                used.append(obj.pos)
        break


def transition(r, e, old):
    from tactics import start

    if not hasattr(e, "family"):
        return
    group = e.family
    room = r.map.rooms[e.room]
    if old < 3 <= e.phase:
        for parent in group[:]:
            if sum(f.room == e.room for f in r.foes) >= room.cap:
                break
            child = copy(parent)
            child.combo = []
            child.key = False
            child.cooldown = 0.55
            child.pos = min(
                (
                    z
                    for z in room.floor - r.g.crates
                    if r.fits(child, z) and all(abs(z - a.pos) >= 1.6 for a in group)
                ),
                key=lambda z: abs(z - parent.pos),
                default=parent.pos,
            )
            r.foes.append(child)
            group.append(child)
        for part in group:
            part.size = 0.76
            part.attack_rate *= 1.35
    for part in group:
        part.phase = e.phase
    if old < 4 <= e.phase:
        center = complex(*room.bounds.center)
        for z in list(r.g.crates):
            if abs(z - center) < 3:
                r.break_box(z)
        for part in group:
            part.combo.clear()
            start(part, "Merge", center, 1)
    if e.phase >= 5:
        r.flood = room.floor


def merge(r, e, dt):
    if e is e.family[0]:
        for part in e.family:
            part.timer -= dt
        if e.timer <= 0:
            for part in e.family[1:]:
                part.retired = True
                r.foes.remove(part)
            del e.family[1:]
            e.pos = e.mark
            e.size = 1.55
            e.attack_rate = encounters.attack_rate(e.rarity)
            e.cast = ""
            e.cooldown = 0.8
            landing(r, e, 3.2)


def landing(r, e, radius):
    r.shake = 0.3
    r.g.sound("quake")
    for p in r.alive():
        if abs(p.pos - e.pos) <= radius and r.line(e.pos, p.pos):
            r.hurt(p, 3 * e.power, e)
            p.stunned = 1
    for j in range(16):
        r.shots.append((e.pos, cmath.rect(4, j * math.pi / 8), 8, SlimeShot.BALL, e))


def rebound(shots, source, z):
    from tactics import unit

    for sign in (-1, 1):
        shots.append(
            (z, unit(source.pos - z) * cmath.rect(5, sign * math.pi / 4), 6, SlimeShot.SPLIT, source)
        )


def ground(r, s, xy):
    if r.locked:
        for z in r.gates:
            x, y = xy(z)
            for i in range(-24, 30, 12):
                pg.draw.line(s, "#cf543d", (x + i, y - 30), (x + i, y + 30), 5)
    if r.dimension:
        s.fill("#05030d")
        center = xy(r.dimension.center)
        for radius in range(330, 0, -6):
            shade = radius // 14
            pg.draw.circle(s, (shade, shade // 2, shade * 2 + 8), center, radius)
        for radius in (327, 331):
            pg.draw.circle(s, "#675499", center, radius, 2)
    for z in r.flood:
        x, y = xy(z)
        pg.draw.rect(s, "#396f49", (x - 30, y - 30, 60, 60))
        pg.draw.circle(
            s, "#6fa445", (x, y), 5 + round(3 * math.sin(r.elapsed * 3 + z.real)), 2
        )
    for z in r.portals:
        for i in range(6):
            pg.draw.circle(s, "#a899ff" if i % 2 else "#170d32", xy(z), 46 - i * 7)
