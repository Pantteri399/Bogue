"""Dungeon masonry, flickering lights and camera-space effects."""

import math
import random
from functools import lru_cache
import pygame as pg


def background(floor, height, left=0, right=21):
    rng = random.Random(826)
    s = pg.Surface(((right - left) * 60, height * 60))
    s.fill("#181a25")
    for x in range(left, right):
        for y in range(height):
            a, b = (x - left) * 60, y * 60
            z = complex(x, y)
            if z in floor:
                for i in range(2):
                    v = rng.randint(71, 86)
                    pg.draw.rect(
                        s, (v, v + 2, v + 11), (a, b + 30 * i, 59, 29), border_radius=3
                    )
                    pg.draw.line(
                        s, "#676975", (a + 3, b + i * 30), (a + 55, b + i * 30), 1
                    )
                if z - 1j not in floor:
                    pg.draw.rect(s, "#31323e", (a, b, 60, 10))
                if rng.random() < 0.17:
                    pg.draw.lines(
                        s,
                        "#343440",
                        False,
                        [
                            (a + 18, b),
                            (a + 34, b + 14),
                            (a + 25, b + 20),
                            (a + 38, b + 29),
                        ],
                        2,
                    )
                if rng.random() < 0.13:
                    pg.draw.circle(s, "#626570", (a + 30, b + 30), 18, 2)
                    pg.draw.lines(
                        s,
                        "#74737c",
                        True,
                        [
                            (a + 30, b + 14),
                            (a + 40, b + 30),
                            (a + 30, b + 46),
                            (a + 20, b + 30),
                        ],
                        2,
                    )
            else:
                # Continuous dressed stone with a bevel only at exposed edges.
                s.blit(
                    masonry(
                        z - 1 in floor,
                        z + 1 in floor,
                        z - 1j in floor,
                        z + 1j in floor,
                        y % 2,
                    ),
                    (a, b),
                )
                continue
            for _ in range(24):
                u, v = rng.randrange(54), rng.randrange(56)
                pg.draw.rect(
                    s,
                    rng.choice(["#3b3b48", "#686776", "#424352"]),
                    (a + u, b + v, rng.randrange(1, 6), 2),
                )
    return s


@lru_cache(40)
def glow(radius, color):
    s = pg.Surface((radius * 2, radius * 2))
    for i in range(radius, 0, -1):
        pg.draw.circle(
            s,
            tuple(int(c * (1 - i / radius) ** 1.55) for c in color),
            (radius, radius),
            i,
        )
    return s


def lights(r, field, xy):
    mask = pg.Surface((210, field.get_height() // 6))
    mask.fill((120, 128, 165))

    def light(z, rad, col):
        x, y = xy(z)
        mask.blit(
            glow(rad, col), (x // 6 - rad, y // 6 - rad), special_flags=pg.BLEND_RGB_ADD
        )

    for z in r.torches:
        x, y = xy(z)
        if not -80 < y < field.get_height() + 80:
            continue
        f = math.sin(r.elapsed * 11 + x + y * 0.01)
        light(z, 40 + round(f * 3), (246, 133, 35))
        pg.draw.line(field, "#2c1f1b", (x, y + 18), (x, y - 2), 9)
        for k, c in ((12, "#ed592d"), (8, "#ffab40"), (4, "#fff5b4")):
            pg.draw.polygon(
                field,
                c,
                [(x - k, y), (x + int(k * f), y - 2 * k - 6), (x + k, y), (x, y + 7)],
            )
        for i in range(3):
            pg.draw.circle(
                field,
                "#ffdb81",
                (
                    x + int(9 * math.sin(i * 4 + r.elapsed * 4)),
                    y - int((r.elapsed * 31 + i * 14) % 42),
                ),
                2,
            )
    for p in r.alive():
        light(p.pos, 48, (165, 171, 166))
    for e in r.foes:
        light(e.pos, 28, (115, 95, 84))
    for z in r.g.fire:
        light(z, 30, (217, 98, 41))
    for z in r.g.bombs:
        light(z, 19, (200, 99, 44))
    field.blit(
        pg.transform.smoothscale(mask, field.get_size()),
        (0, 0),
        special_flags=pg.BLEND_RGB_MULT,
    )


def boss_cues(r, s, xy):
    for e in r.foes:
        if not e.big:
            continue
        x, y = xy(e.pos)
        if e.cry > 0:
            for i in range(3):
                radius = round(45 + ((1 - e.cry) * 225 + i * 60) % 180)
                pg.draw.circle(s, "#ffbf6a", (x, y), radius, 4)
        if e.ranged and e.windup:
            end = xy(e.pos + e.facing * 6)
            for sign in (-1, 1):
                v = sign * 0.65j * e.facing
                pg.draw.line(
                    s, "#ff8557", xy(e.pos + v), xy(e.pos + v + 6 * e.facing), 5
                )
            for j in range(1,7):
                tip = e.pos + e.facing*j
                pg.draw.lines(s, "#ffc174", False,
                              [xy(tip+e.facing*a) for a in (-.3+.38j,0,-.3-.38j)], 4)
    for z, d, t, _, _ in r.waves:
        for i in range(5):
            p = z + d * (0.42 - t) * 14 - i * 0.22 * d
            pg.draw.lines(s, "#ff762e" if i else "#ffda80", False,
                          [xy(p+d*a) for a in (-.4+.82j,-.1+.5j,-.2+.22j,0,-.2-.22j,-.1-.5j,-.4-.82j)], 9-i)


@lru_cache(32)
def masonry(west, east, north, south, odd):
    tile = pg.Surface((60, 60))
    for y in range(60):
        v = 89 - y // 6
        if north and y < 5:
            v += (67, 45, 28, 15, 6)[y]
        if south and y >= 36:
            v = 112 if y == 36 else 66 - (y - 37) * 2
        pg.draw.line(tile, (v, v - 2, v + 14), (0, y), (59, y))
    for x, edge in ((0, west), (59, east)):
        if edge:
            pg.draw.line(tile, "#9995aa", (x, 0), (x, 59), 3)
    seam = 30 if odd else 0
    pg.draw.line(tile, "#454354", (seam, 2), (seam, 59))
    pg.draw.line(tile, "#6a687a", (seam + 1, 3), (seam + 1, 35))
    if not north:
        pg.draw.line(tile, "#424050", (0, 0), (59, 0))
        pg.draw.line(tile, "#706e80", (0, 1), (59, 1))
    return tile


@lru_cache(34)
def crate(wide, variant):
    width = 120 if wide else 60
    tile = pg.Surface((width, 60), pg.SRCALPHA)
    rng = random.Random(variant)
    tint = rng.randint(-10, 10)
    pg.draw.rect(tile, "#362324", (2, 3, width - 4, 57), border_radius=5)
    for i in range(4):
        value = tint + rng.randrange(-8, 9)
        y = 6 + i * 12
        pg.draw.rect(
            tile, (157 + value, 94 + value, 50 + value), (6, y, width - 12, 11)
        )
        for _ in range(width // 9):
            x = rng.randrange(7, width - 20)
            pg.draw.line(tile, "#784328", (x, y + 5), (x + 12, y + 5))
    for i in range(width // 60):
        a, b = i * 60 + 10, i * 60 + 50
        if (variant + i) % 2:
            a, b = b, a
        pg.draw.line(tile, "#60371e", (a, 48), (b, 10), 12)
        pg.draw.line(tile, "#cd9053", (a, 46), (b, 8), 8)
    for y in (5, 45):
        pg.draw.rect(tile, (183 + tint, 121 + tint, 65 + tint), (5, y, width - 10, 9))
        pg.draw.line(tile, "#ecc389", (6, y), (width - 7, y))
        for x in (10, width - 10):
            pg.draw.circle(tile, "#432d20", (x, y + 4), 2)
    if wide:
        pg.draw.rect(tile, "#49404a", (56, 4, 8, 51))
        for y in (10, 49):
            pg.draw.circle(tile, "#d4b68f", (60, y), 2)
    return tile
