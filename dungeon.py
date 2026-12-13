"""Dungeon masonry, flickering lights and camera-space effects."""

import math
import random
from functools import lru_cache
import pygame as pg


def background(floor, height):
    rng = random.Random(826)
    s = pg.Surface((1260, height * 60))
    s.fill("#181a25")
    for x in range(21):
        for y in range(height):
            a, b = x * 60, y * 60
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
                pg.draw.rect(s, "#191724", (a, b, 60, 60))
                pg.draw.rect(s, "#474353", (a + 1, b + 3, 57, 51), border_radius=3)
                for i in range(2):
                    pg.draw.rect(s, "#252333", (a + 2, b + 23 + i * 15, 55, 13))
                pg.draw.rect(s, "#9691a0", (a + 1, b, 58, 25), border_radius=4)
                pg.draw.rect(s, "#656272", (a + 3, b + 4, 54, 22), border_radius=3)
                for j in (6, 48):
                    pg.draw.rect(s, "#b19b7c", (a + j, b + 8, 5, 6))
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
            pg.draw.circle(s, "#ffc174", end, 34, 4)
    for z, d, t, _, _ in r.waves:
        for i in range(5):
            p = z + d * (0.42 - t) * 14 - i * 0.22 * d
            pg.draw.circle(s, "#ff762e", xy(p), 34 - i * 4, 5)
            pg.draw.circle(s, "#ffda80", xy(p), 17 - i * 3)
