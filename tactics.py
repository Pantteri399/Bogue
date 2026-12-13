"""Combat timing in seconds, distances in world squares."""

from dataclasses import dataclass
import math
import cmath
import random
import encounters as enc


def unit(z):
    return z / abs(z) if z else 1j


def cell(z):
    return complex(math.floor(z.real + 0.5), math.floor(z.imag + 0.5))


@dataclass
class Field:
    kind: str
    pos: complex
    radius: float
    delay: float
    life: float
    source: object = None
    spent: bool = False


def hit(e, damage, origin):
    """Use the actual attack origin for guards, including remote devices."""
    front = ((origin - e.pos) * e.facing.conjugate()).real > 0
    if e.kind == "Wisp" and e.cast != "Orb":
        return False
    if not front:
        e.exposed = 1.6
    if front and e.exposed <= 0:
        if e.kind == "Shield Skeleton":
            return False
        if "Armored" in e.mods or e.kind == "The Forgotten Knight":
            damage *= 0.25
    if e.cast in ("Howl", "Revive"):
        e.cast = ""
        e.cooldown = 2
    e.hp -= damage
    return True


def fields(r, dt):
    for f in r.fields[:]:
        f.delay -= dt
        if f.delay > 0:
            continue
        f.life -= min(dt, -f.delay)
        if f.life <= 0:
            r.fields.remove(f)
        if f.kind == "Skill":
            continue
        if f.kind == "Shell" and not f.spent:
            for e in r.foes:
                if abs(e.pos - f.pos) <= f.radius:
                    hit(e, 3, f.pos)
            f.spent = True
        for p in r.alive():
            if abs(p.pos - f.pos) > f.radius:
                continue
            if f.kind in ("Ice", "Web"):
                p.chill = 0.25
            elif f.kind == "Pull":
                if r.line(p.pos, f.pos):
                    r.g.walk(
                        p,
                        unit(f.pos - p.pos)
                        * min(abs(f.pos - p.pos), min(dt, -f.delay) * 6),
                    )
            else:
                r.hurt(p, f.source.power if f.source else 1, f.source)


def aura(r, e, dt):
    e.aura_time -= dt
    e.trail -= dt
    if "Frost" in e.mods and e.trail <= 0:
        r.fields.append(Field("Ice", e.pos, 0.75, 0, 2, e))
        e.trail = 1.3
    if e.aura_time > 0:
        return
    e.aura_time = 6
    if "Windbound" in e.mods:
        r.fields.append(Field("Pull", e.pos, 3.8, 1.3, 0.24, e))
    if "Unstable" in e.mods:
        d = unit(e.facing)
        for i in (-1, 0, 1):
            z = cell(e.pos + d * i * 2)
            if r.clear(z):
                r.fields.append(Field("Bolt", z, 0.69, 1.3 + i * 0.12, 0.24, e))


def free(r, e, z, players=True):
    return (
        r.fits(e, z)
        and (e.kind in ("Bat", "Wisp") or cell(z) not in r.g.crates)
        and cell(z) not in r.g.bombs
        and all(f is e or abs(f.pos - z) >= f.radius + e.radius for f in r.foes)
        and (not players or all(abs(p.pos - z) > e.radius + 0.36 for p in r.alive()))
    )


def shoot(r, e, d, speed):
    r.shots.append((e.pos, d * speed, 2.4, e.power, e))


def start(e, name, z, time, radius=1):
    e.goal = None
    e.cast = name
    e.mark = z
    e.timer = e.duration = time
    e.area = radius
    e.facing = unit(z - e.pos)


def release(r, e):
    name = e.cast
    e.cast = ""
    e.cooldown = 2.4
    if e.kind in enc.BOSSES:
        e.cooldown = (0.36 if e.combo else 2.25) + (0.55 if not e.boss else 0)
        if not e.combo:
            e.exposed = 2.15
    if name in ("Rush", "Dive", "Charge"):
        e.rush = abs(e.mark - e.pos)
        return
    if name == "Dig":
        if (
            free(r, e, e.mark)
            and e.mark not in r.map.vault.inside
            and all(cell(p.pos) != e.mark for p in r.alive())
        ):
            e.pos = e.mark
            start(e, "Erupt", e.pos, 0.8, 1.45)
        else:
            e.cooldown = 0.55
        return
    if name == "Flame shot":
        shoot(r, e, e.facing, 5.1)
    elif name == "Web":
        r.fields.append(Field("Web", e.mark, 1.3, 0, 4, e))
    elif name == "Lob":
        r.fields.append(Field("Shell", e.mark, 1.55, 0, 0.32, e))
    elif name == "Orb":
        shoot(r, e, e.facing, 2.75)
    elif name == "Howl":
        r.g.sound("roar")
        for f in r.foes:
            if f is not e and not f.big and abs(f.pos - e.pos) < 8:
                f.rally = e
                f.goal = None
    elif name == "Revive":
        room = r.map.rooms[e.room]
        if e.mark in r.graves and sum(f.room == e.room for f in r.foes) < room.cap:
            bone = type(e)("Skeleton", e.mark, room=e.room)
            if free(r, bone, e.mark):
                r.graves.remove(e.mark)
                bone.reborn = True
                r.foes.append(bone)
    elif name.startswith("Bones"):
        e.spin = 1 if name == "Bones CW" else -1
        e.volley = 3
        e.beat = 0
        e.cooldown = max(1.65, e.cooldown)
        r.summon(e)
    elif name == "Vents":
        r.summon(e)
    else:
        if name == "Leap":
            if not free(r, e, e.mark, False):
                e.cooldown = 1.5
                return
            e.pos = e.mark
            r.summon(e)
        landed = False
        for p in r.alive():
            d = p.pos - e.pos
            if (
                abs(d) <= e.area
                and r.line(e.pos, p.pos)
                and (
                    name in ("Leap", "Erupt", "Snap")
                    or (d * e.facing.conjugate()).real >= 0
                )
            ):
                r.hurt(p, e.power, e)
                landed = True
        if not landed:
            e.exposed = 1.6
    if "Enraged" in e.mods:
        r.fields.append(Field("Fire", e.mark, 0.85, 0.7, 1.6, e))


def boss_pattern(r, e, p):
    k = e.kind
    if not e.combo:
        if k == "Slime King":
            e.combo = ["Leap"] * e.phase
        elif k == "Bone Emperor":
            e.combo = ["Bones CCW" if e.phase > 1 else "Bones CW"]
        elif k == "The Forgotten Knight":
            e.combo = ["Charge"] + ["Swing"] * e.phase
        elif k == "Dungeon Heart":
            e.combo = ["Vents"]
        else:
            e.combo = ["Leap", "Charge"]
            if e.phase >= 2:
                e.combo.append("Bones CCW")
            if e.phase >= 3:
                e.combo.extend(["Vents", "Swing"])
        if not e.boss:
            e.combo = e.combo[:1]
    move = e.combo.pop(0)
    wind = 1.35 - 0.13 * (e.phase - 1) + (0.35 if not e.boss else 0)
    z = p.pos
    if move == "Leap":
        sites = [
            cell(z) + complex(x + 0.5, y + 0.5)
            for x in range(-3, 3)
            for y in range(-3, 3)
        ]
        sites = [
            m
            for m in sites
            if free(r, e, m)
            and all(
                m + d in r.map.rooms[e.room].floor - r.g.crates
                for d in (0.5 + 0.5j, 0.5 - 0.5j, -0.5 + 0.5j, -0.5 - 0.5j)
            )
        ]
        z = min(sites, key=lambda m: abs(m - z), default=e.pos)
        start(e, move, z, wind, 2.15)
    elif move == "Vents":
        room = r.map.rooms[e.room]
        sites = [
            m
            for m in room.floor
            if r.clear(m)
            and abs(m - z) < 6
            and m not in room.thresholds
            and sum(r.clear(m + d) and m + d not in r.g.bombs for d in (1, -1, 1j, -1j))
            >= 2
        ]
        random.shuffle(sites)
        chosen = []
        for m in sorted(sites, key=lambda m: abs(m - z)):
            if all(abs(m - a) >= 2.8 for a in chosen):
                chosen.append(m)
                r.fields.append(Field("Vent", m, 0.94, wind, 1.7, e))
                if len(chosen) >= 3 + e.phase * 2:
                    break
        start(e, move, e.pos, wind, 0)
    elif move == "Charge":
        start(e, move, e.pos + unit(z - e.pos) * 7, wind)
    else:
        start(e, move, e.pos + unit(z - e.pos), wind * 0.8, 2.45)


def think(r, e, p, dt):
    """Return True when the special move owns this frame, else use normal steering."""
    k = e.kind
    d = p.pos - e.pos
    dist = abs(d)
    e.exposed -= dt
    e.heal -= dt
    aura(r, e, dt)
    if k in enc.BOSSES:
        phases = 3 if k == "The Abyss Lord" else 2
        phase = min(phases, 1 + int((1 - e.hp / e.maxhp) * phases))
        if phase > e.phase:
            e.phase = phase
            r.hint, r.hint_time = f"{k}  /  Phase {phase}", 2
            r.g.sound("roar")
    if e.volley:
        e.beat -= dt
        if e.beat <= 0:
            for j in range(8):
                shoot(
                    r,
                    e,
                    cmath.exp(1j * (j * math.pi / 4 + e.spin * (3 - e.volley) * 0.26)),
                    3.3,
                )
            e.volley -= 1
            e.beat = 0.48
        return True
    if e.stun > 0:
        e.stun -= dt
        return True
    if e.rush > 0:
        step = min(e.rush, dt * 9)
        z = e.pos + e.facing * step
        if not free(r, e, z, False):
            e.rush = 0
            e.stun = e.exposed = 1.45
        else:
            e.pos = z
            e.rush -= step
            for q in r.alive():
                if abs(q.pos - z) < e.radius + 0.45:
                    r.hurt(q, e.power, e)
            if e.rush <= 0:
                e.exposed = 1.3
                if "Enraged" in e.mods:
                    r.fields.append(Field("Fire", z, 0.85, 0.7, 1.6, e))
        return True
    if e.cast:
        e.timer -= dt
        if e.timer <= 0:
            release(r, e)
        return True
    if k == "Mimicling" and not e.revealed:
        if dist < 2.1:
            e.revealed = True
            start(e, "Snap", e.pos, 0.85, 1.55)
        return True
    if k in ("The Enraged Demon", "Big Demon"):
        return False
    if k in enc.BOSSES:
        if e.cooldown <= 0 and (dist < 8 or k == "Dungeon Heart" or e.combo):
            boss_pattern(r, e, p)
            return True
        return k == "Dungeon Heart" or dist < 3 or bool(e.combo)
    if e.cooldown <= 0:
        graves = [
            z
            for z in r.graves
            if k == "Necromancer"
            and e.room in r.map.rooms
            and z in r.map.rooms[e.room].floor
            and abs(z - e.pos) < 7
        ]
        if k == "Necromancer" and graves:
            start(e, "Revive", min(graves, key=lambda m: abs(m - e.pos)), 1.6)
        elif k == "Pack Howler" and dist < 8:
            start(e, "Howl", e.pos, 1.35, 2)
            r.g.sound(420)
        elif k == "Spider" and dist < 5:
            start(e, "Web", p.pos, 0.9, 1.3)
        elif k == "Bombardier" and dist < 8:
            start(e, "Lob", cell(p.pos), 1.5, 1.55)
        elif k == "Wisp" and dist < 7:
            start(e, "Orb", p.pos, 1.65)
        elif k in ("Bat", "Charger") and dist < 6:
            start(
                e,
                "Rush" if k == "Charger" else "Dive",
                e.pos + unit(d) * min(7, dist + 1.6),
                0.95,
            )
        elif k == "Burrower" and dist < 7:
            sites = [
                cell(p.pos) + off
                for off in (1, -1, 1j, -1j)
                if free(r, e, cell(p.pos) + off)
                and r.visible(e, e.pos, cell(p.pos) + off)
            ]
            if sites:
                start(e, "Dig", min(sites, key=lambda m: abs(m - e.pos)), 1.2)
        elif dist < 1.3 and (
            k in enc.CREATURES or "Enraged" in e.mods or "Armored" in e.mods
        ):
            start(e, "Bash", e.pos + unit(d), 0.66, 1.45)
        if e.cast:
            return True
    if k == "Pack Howler" and dist < 3 and not e.rally:
        away = e.pos - unit(d) * dt * e.stats.speed * 1.5 * (0.55 if e.slow > 0 else 1)
        if free(r, e, away):
            e.pos = away
        return True
    return k in ("Wisp", "Pack Howler", "Bombardier") and dist < 4
