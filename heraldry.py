"""Paint Rogue tells at the same world coordinates used for combat."""

import math
import pygame as pg
import encounters as enc
import ritual

INK = "#211b24"
GOLD = "#ffda77"
IVORY = "#fff1cd"
RED = "#ff764c"


def ring(s, point, radius, color):
    pg.draw.circle(s, INK, point, radius + 2, 7)
    pg.draw.circle(s, color, point, radius, 4)


def shockwave(s, center, radius, life, holy):
    fade = max(0, min(1, life / 0.32))
    wave = round(radius * (1 - 0.85 * fade**3))
    layer = pg.Surface((2 * radius + 2,) * 2, pg.SRCALPHA)
    c = radius + 1
    heat = (255, 54, 24) if holy else (255, 145, 32)
    pg.draw.circle(layer, (*heat, round(80 * fade)), (c, c), radius)
    for width, alpha in ((26, 130), (14, 220)):
        pg.draw.circle(layer, (*heat, round(alpha * fade)), (c, c), wave, width)
    light = (255, 241, 172, round(255 * fade))
    pg.draw.circle(layer, light, (c, c), wave, 5)
    for i in range(32):
        angle = math.tau * i / 32
        direction = pg.Vector2(math.cos(angle), math.sin(angle))
        tip = pg.Vector2(c, c) + direction * wave
        pg.draw.line(layer, light, tip, tip - direction * wave * (0.1 + 0.1 * (i % 3)), 3)
    s.blit(layer, layer.get_rect(center=center))


def tells(r, s, xy):
    for f in r.fields:
        color = {
            "Ice": "#76eaff",
            "Web": "#c3c0d0",
            "Skill": (
                GOLD
                if f.kind == "Skill" and f.source and f.source.build.holy
                else "#7affd9"
            ),
            "Bolt": "#b499ff",
            "Pull": IVORY,
        }.get(f.kind, RED)
        x, y = xy(f.pos)
        rad = round(f.radius * 60)
        if f.kind == "Skill" and f.source and f.source.build.job == "Demolitionist":
            shockwave(s, (x, y), rad, f.life, f.source.build.holy)
            color = RED if f.source.build.holy else GOLD
        ring(s, (x, y), rad, color if f.delay <= 0 else GOLD)
        if f.delay > 0:
            pg.draw.circle(
                s, color, (x, y), max(2, int(rad * min(1, f.delay / 1.6))), 3
            )
        elif f.kind != "Skill":
            for j in range(8):
                a = j * math.pi / 4 + r.elapsed * (f.kind != "Web")
                pg.draw.line(
                    s, color, (x, y), (x + rad * math.cos(a), y + rad * math.sin(a)), 2
                )
            if f.kind == "Web":
                pg.draw.circle(s, color, (x, y), rad // 2, 2)
    for e in r.foes:
        if not e.cast:
            continue
        x, y = xy(e.pos)
        m = xy(e.mark)
        fraction = e.timer / e.duration
        if getattr(e, "special", False):
            if hasattr(e, "targets"):
                for z in e.targets:
                    ring(s, xy(z), int(e.area * 60), RED)
            else:
                for ray in e.rays:
                    pg.draw.line(s, GOLD, (x, y), xy(e.pos + ray * 5), 3)
        elif e.cast in ("Solar fan", "Crossfire", "Pulse", "Bone fan", "Fireballs"):
            for ray in e.rays:
                pg.draw.line(s, GOLD, (x, y), xy(e.pos + ray * 4), 3)
        elif e.cast in ("Dive", "Rush", "Charge", "Orb"):
            for side in (-1, 1):
                off = e.facing * 1j * side * (e.radius + 0.35)
                pg.draw.line(s, RED, xy(e.pos + off), xy(e.mark + off), 4)
        elif e.cast in ("Swing", "Bash", "Erupt", "Snap", "Howl"):
            ring(s, (x, y), int(e.area * 60), RED)
        elif e.cast.startswith("Bones"):
            sign = -1 if e.cast.endswith("CCW") else 1
            for i in range(8):
                a = i * math.pi / 4 + 0.25 * sign * (1 - fraction)
                pg.draw.line(
                    s, GOLD, (x, y), (x + 110 * math.cos(a), y + 110 * math.sin(a)), 3
                )
        elif e.cast != "Vents":
            ring(s, m, int(e.area * 60), RED)
            pg.draw.circle(s, GOLD, m, max(2, int(e.area * 60 * fraction)), 3)
            if e.cast in ("Revive", "Dig", "Lob"):
                z = e.mark + (e.pos - e.mark) * fraction
                if e.cast == "Lob":
                    z -= 1.5j * math.sin(fraction * math.pi)
                pg.draw.circle(s, GOLD, xy(z), 10)
                if e.cast == "Revive":
                    pg.draw.line(s, "#8cffba", (x, y), m, 4)


def aura(s, x, y, e, t):
    for i, name in enumerate(e.mods):
        radius = (60 if e.big else 32) + i * 10
        color = enc.MODIFIERS[name].color
        pg.draw.circle(s, INK, (x, y), radius, 5)
        pg.draw.circle(s, color, (x, y), radius, 2)
        for j in range(8):
            a = t * (1 + i) + j * math.pi / 4
            u, v = x + round(radius * math.cos(a)), y + round(radius * math.sin(a))
            if name == "Enraged":
                pg.draw.polygon(
                    s, color, [(u - 5, v), (u, v - 14 - j % 3 * 3), (u + 6, v)]
                )
                pg.draw.circle(s, GOLD, (u, v - 3), 3)
            elif name == "Windbound":
                pg.draw.arc(s, color, (u - 9, v - 8, 20, 16), a, a + 3, 3)
            elif name == "Armored":
                pg.draw.rect(s, color, (u - 5, v - 5, 10, 10))
            elif name == "Frost":
                pg.draw.circle(s, color, (u, v), 7, 3)
            elif name == "Unstable":
                pg.draw.lines(
                    s,
                    color,
                    False,
                    [(u - 6, v + 7), (u + 4, v), (u - 3, v), (u + 6, v - 8)],
                    3,
                )
            else:
                pg.draw.circle(s, color, (u, v), 6)
                pg.draw.circle(s, IVORY, (u - 1, v - 2), 2)


def creature(s, x, y, e, t):
    """Small carved silhouettes with rarity-colored bodies and ivory eyes."""
    k = e.kind
    c = e.stats.color if e.immune <= 0 else IVORY

    def poly(color, *pts):
        points = [(x + a, y + b) for a, b in pts]
        pg.draw.polygon(s, color, points)
        pg.draw.lines(s, INK, True, points, 3)

    def disk(dx, dy, r, color):
        pg.draw.circle(s, INK, (x + dx, y + dy), r + 3)
        pg.draw.circle(s, color, (x + dx, y + dy), r)

    if k == "Caterpillar":
        for j in range(4):
            disk(
                j * 10 - 16,
                round(4 * math.sin(5 * t + j)),
                10,
                c if j % 2 else "#85bb42",
            )
        for j in (-1, 1):
            disk(15 + j * 5, -3, 2, IVORY)
        return
    if k == "Mimicling" and not e.revealed:
        disk(0, 0, 12, "#d3983d")
        pg.draw.circle(s, GOLD, (x, y), 8, 2)
        return
    if e.big:
        if k == "Dungeon Heart":
            disk(0, 0, 51, c)
            disk(0, 0, 42, "#76523b")
            poly(
                "#dd4564",
                (-34, -13),
                (-17, -31),
                (0, -18),
                (17, -31),
                (34, -13),
                (0, 34),
            )
            disk(0, -6, 9, IVORY)
            return
        if k == "Slime King":
            pg.draw.rect(s, INK, (x - 52, y - 32, 104, 72), border_radius=27)
            pg.draw.rect(s, c, (x - 47, y - 27, 94, 62), border_radius=24)
        else:
            disk(0, -4, 39, c)
            for i in (-1, 1):
                disk(i * 39, 20, 16, "#997555")
                if k == "The Abyss Lord":
                    poly("#7759ad", (i * 18, -15), (i * 65, -62), (i * 49, 12))
            if k == "Bone Emperor":
                for j in range(-2, 3):
                    pg.draw.rect(s, IVORY, (x + j * 9 - 3, y + 22, 6, 14))
            if k == "The Forgotten Knight":
                poly("#534b49", (-35, -15), (35, -15), (0, 31))
        poly(
            GOLD,
            (-28, -27),
            (-33, -56),
            (-14, -42),
            (0, -64),
            (14, -42),
            (33, -56),
            (28, -27),
        )
        for i in (-1, 1):
            disk(i * 15, 0, 6, RED)
    else:
        if k == "Spider":
            for j in range(4):
                for i in (-1, 1):
                    pg.draw.lines(
                        s,
                        INK,
                        False,
                        [
                            (x, y),
                            (x + i * 23, y + j * 10 - 20),
                            (x + i * 34, y + j * 11 - 10),
                        ],
                        6,
                    )
        if k == "Bat":
            for i in (-1, 1):
                poly(
                    c,
                    (i * 8, 5),
                    (i * 39, -15 + 13 * math.sin(t * 10)),
                    (i * 32, 12),
                    (i * 23, 6),
                    (i * 14, 18),
                )
        if k == "Wisp":
            poly(c, (-16, 0), (0, -35), (18, 1), (4, 29))
            ring(s, (x, y), 24, GOLD if e.cast else "#9beefa")
        if k in ("Charger", "Pack Howler", "Burrower"):
            for i in (-1, 1):
                poly(
                    IVORY if k == "Charger" else c, (0, -5), (i * 23, -32), (i * 18, 5)
                )
        if k == "Necromancer":
            poly("#573c60", (-26, 23), (-20, -19), (6, -34), (26, 23))
            pg.draw.line(s, "#bc8456", (x + 25, y - 22), (x + 25, y + 27), 5)
            disk(25, -22, 7, "#76ffab")
        disk(0, 0, 15 if k in ("Bat", "Wisp", "Necromancer") else 20, c)
        if k == "Burrower":
            for j in range(-2, 3):
                disk(j * 10, 15, 7, "#976549")
        if k == "Pack Howler":
            disk(0, 9, 7, INK)
        if k == "Mimicling":
            for j in (-1, 0, 1):
                poly(IVORY, (j * 10 - 5, 5), (j * 10 + 5, 5), (j * 10, 15))
        if k == "Bombardier":
            disk(18, 9, 13, "#463742")
            disk(23, -7, 4, GOLD)
        for i in (-1, 1):
            disk(i * 7, -4, 3, IVORY)
    if k in ("Shield Skeleton", "The Forgotten Knight") and e.exposed <= 0:
        point = complex(x, y) + e.facing * (38 if e.big else 22)
        edge = 1j * e.facing * (30 if e.big else 19)
        ends = [(z.real, z.imag) for z in (point - edge, point + edge)]
        pg.draw.line(s, INK, *ends, 15)
        pg.draw.line(s, GOLD, *ends, 9)


def tags(s, x, y, e):
    if e.kind == "Mimicling" and not e.revealed:
        return
    tags = []
    if e.echo:
        tags.append("Echo " + enc.TITLES[e.kind][0].split()[0])
    if e.mods:
        tags.append(e.modifier)
    if e.cast:
        tags.append(e.cast)
    elif e.stun > 0:
        tags.append("Stunned")
    elif e.heal > 0:
        tags.append("+ HP")
    elif e.exposed > 0 and (
        "Armored" in e.mods or e.kind in ("Shield Skeleton", "The Forgotten Knight")
    ):
        tags.append("Open")
    if e.boss and e.kind == "The Enraged Demon" and e.cry > 0:
        tags.append("Roar!")
    for i, msg in enumerate(reversed(tags)):
        im = pg.font.Font(None, 17).render(msg, True, IVORY if i else GOLD, INK)
        rect = im.get_rect(center=(x, y - 10 - 13 * i)).clamp(s.get_rect())
        s.blit(im, rect)


def stripes(canvas, e):
    # Clip diagonal bands to the opaque sprite.
    bands = pg.mask.from_surface(canvas).to_surface(
        setcolor=enc.STRIPES[e.rarity], unsetcolor=(0, 0, 0, 0)
    )
    for x in range(-320, 320, 18):
        pg.draw.line(bands, (0, 0, 0, 0), (x, 0), (x + 320, 320), 10)
    canvas.blit(bands, (0, 0))
