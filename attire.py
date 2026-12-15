"""Wearable layers in robot-local coordinates. Never modify gameplay state."""

import math
from functools import lru_cache

import pygame as pg

INK = "#24202a"
GOLD = "#ffda59"
LIGHT = "#fff4ba"
IRON = "#8795aa"
ICE = "#81edff"
RED = "#fa515b"
LEATHER = "#a75834"
GREEN = "#9ce362"
PURPLE = "#b598ff"


BLESSING_COLORS = dict(
    Fleet=ICE,
    Might=GOLD,
    Mastery=GREEN,
    Vigor=RED,
    Haste=PURPLE,
    Prosperity=LIGHT,
    Resolve=IRON,
)


@lru_cache(None)
def glow(k):
    s = pg.Surface((90 * k, 90 * k), pg.SRCALPHA)
    for r in range(44, 17, -1):
        pg.draw.circle(s, (255, 223, 70, (45 - r) * 3), (45 * k, 45 * k), r * k)
    return s


class Outfit:
    def __init__(self, s, x, y, k, b, t, stride, bounce, col):
        self.s, self.x, self.y, self.k = s, x, y + bounce * k, k
        self.b, self.t, self.stride, self.bounce, self.col = b, t, stride, bounce, col
        self.metal = GOLD if b.holy else IRON

    def pt(self, x, y):
        return self.x + round(x * self.k), self.y + round(y * self.k)

    def line(self, color, w, *points):
        pg.draw.lines(self.s, color, False, [self.pt(*p) for p in points], w * self.k)

    def gem(self, x, y, color, r=3):
        pg.draw.circle(self.s, INK, self.pt(x, y), (r + 1) * self.k)
        pg.draw.circle(self.s, color, self.pt(x, y), r * self.k)
        if r >= 3:
            pg.draw.circle(self.s, LIGHT, self.pt(x - 1, y - 1), self.k)

    def shape(self, color, *points):
        pts = [self.pt(*p) for p in points]
        pg.draw.polygon(self.s, color, pts)
        pg.draw.lines(self.s, INK, True, pts, self.k)

    def back(self):
        b, t = self.b, self.t
        a = b.ranks
        wave = math.sin(t * 5)
        if b.void:
            for i in range(8):
                angle = t * 2 + i * math.pi / 4
                self.gem(34 * math.cos(angle), 34 * math.sin(angle), PURPLE, 4)
        elif b.holy:
            self.s.blit(glow(self.k), self.pt(-45, -45))
            for i in range(4):
                self.gem(
                    (-1) ** i * (24 + 5 * math.sin(t + i)),
                    20 - (t * 15 + i * 13) % 52,
                    LIGHT,
                    1,
                )
        if a["Echo"]:
            for side in (-1, 1):
                self.line(PURPLE, 2, (side * 24, -17), (side * 27, -13), (side * 27, 1))
        if b.job == "Knight":
            self.shape(
                "#a3364c",
                (-15, 0),
                (-24 + wave * 4, 25),
                (0, 20),
                (22 + wave * 4, 25),
                (15, 0),
            )
        if b.job == "Scout":
            end = -29 - 4 * a["Dash distance"]
            self.shape(
                self.col,
                (-9, 6),
                (end, 1 + wave * 5),
                (end + 4, 6 + wave * 5),
                (end, 10 + wave * 5),
                (-8, 12),
            )
        if a["Rations"] or b.job == "Demolitionist":
            self.shape(LEATHER, (-29, -4), (-16, -4), (-16, 17), (-29, 17))
            self.line(GOLD if a["Rations"] else RED, 3, (-28, 1), (-19, 1))
            if a["Rations"]:
                self.gem(-27, -3, LIGHT, 3)
        for side in (-1, 1):
            if a["Grace"]:
                for j in range(2 + a["Grace"]):
                    self.shape(
                        LIGHT if not j else "#e2d9be",
                        (side * 16, 9),
                        (side * (32 + 3 * a["Grace"] - j * 3), -10 + j * 7 + wave * 4),
                        (side * 27, 10 + j * 4),
                    )
            if b.job == "Engineer" or a["Tempo"]:
                x = side * 24
                for i in range(4):
                    v = (7 + a["Tempo"]) * math.cos(t + i * math.pi / 4)
                    w = (7 + a["Tempo"]) * math.sin(t + i * math.pi / 4)
                    self.line(
                        GOLD if a["Tempo"] else self.metal,
                        3,
                        (x - v, -14 - w),
                        (x + v, -14 + w),
                    )
                self.gem(x, -14, self.metal, 4)
                if a["Tempo"] > 1:
                    self.gem(x, -14, ICE, 2)
            if a["Speed"] or a["Dash cooldown"]:
                y = 21 - self.bounce + min(0, side * self.stride * 8)
                self.line(
                    ICE if a["Dash cooldown"] else self.col,
                    3,
                    (side * 11, y),
                    (side * (20 + 6 * a["Dash cooldown"]), y - 3 + wave),
                )
        for i in range(a["Dash charge"]):
            self.gem((-1) ** i * 30, -21 + wave * 3, self.metal if b.holy else ICE, 3)

    def front(self):
        b, t = self.b, self.t
        job, a = b.job, b.ranks
        m = self.metal
        # Class silhouettes leave the visor and colored face frame visible.
        if job == "Alchemist":
            self.shape(
                "#62428d",
                (-24, -16),
                (-13, -23),
                (-6, -37),
                (11, -32),
                (4, -30),
                (17, -19),
                (25, -16),
            )
            self.line(m, 3, (-13, -22), (13, -22))
        elif job == "Scout":
            self.shape(
                "#27564b",
                (-23, -4),
                (-24, -19),
                (-6, -29),
                (13, -25),
                (23, -18),
                (23, -4),
                (17, -15),
                (0, -18),
                (-17, -15),
            )
            self.line(self.col, 3, (-16, 5), (0, 7), (15, 5))
        elif job in ("Knight", "Warden"):
            self.shape(
                m, (-22, -15), (-17, -24), (0, -28), (17, -24), (22, -15), (0, -17)
            )
            self.line(LIGHT, 3, (0, -26), (0, -15))
            if job == "Knight":
                self.shape(RED, (-3, -27), (0, -34), (13, -32), (6, -30), (4, -26))
                scale = b.sword_scale
                self.shape(m, (20, 9), (22 + 5*scale, 9 - 17*scale),
                           (22 + 9*scale, 9 - 21*scale), (22 + 9*scale, 9 - 15*scale), (24, 10))
                if a["Enrage"]:
                    self.gem(22, 8, RED, 4)
                if a["Close guard"]:
                    self.shape(IRON, (-30, -5), (-16, -5), (-16, 9), (-23, 16), (-30, 9))
                if a["Hold fast"]:
                    self.line(GREEN, 3, (-23, 0), (-23, 10))
                    self.line(GREEN, 3, (-28, 5), (-18, 5))
                self.line(GOLD, 3, (16, 6), (28, 11))
            else:
                self.shape(
                    m, (-32, 1), (-22, -3), (-13, 1), (-14, 15), (-22, 22), (-31, 15)
                )
                self.shape(self.col, (-28, 4), (-17, 4), (-22, 16))
        elif job == "Engineer":
            self.line(LEATHER, 4, (-21, -18), (21, -18))
            for x in (-9, 9):
                self.gem(x, -19, ICE, 5)
        elif job == "Demolitionist":
            self.line(RED, 5, (-21, -17), (21, -17), (28, -11))
            self.gem(0, -18, GOLD if b.holy else LIGHT)
        if a["Scholar"] or a["Far sight"]:
            for x in ((-7, 7) if a["Scholar"] else (7,)):
                pg.draw.circle(
                    self.s,
                    GOLD if x == 7 and a["Far sight"] else LIGHT,
                    self.pt(x, -6),
                    7 * self.k,
                    self.k,
                )
            if a["Far sight"]:
                self.line(GOLD, 1, (14, -6), (16, 4))
        if a["Second wind"]:
            self.shape("#ff784c", (-17, -16), (-26, -31), (-19, -29), (-15, -23))
        if a["Arc flash"]:
            self.line(GOLD, 3, (16, -19), (22, -28), (17, -27), (22, -34))
        for side in (-1, 1):
            x = side * 21
            y = 11 + side * self.stride * 8
            foot = 21 - self.bounce + min(0, side * self.stride * 8)
            if a["Trail boots"] or a["Speed"] or a["Plating"] or a["Footwork"]:
                self.line(
                    LEATHER if a["Trail boots"] else m,
                    5,
                    (side * 6, foot),
                    (side * 16, foot),
                )
                if a["Plating"]:
                    self.line(LIGHT, 2, (side * 4, foot), (side * 17, foot))
                if a["Plating"] == 2:
                    self.gem(side * 11, foot, GOLD, 2)
                if a["Speed"]:
                    self.line(ICE, 2, (side * 6, foot + 2), (side * 16, foot + 2))
                if a["Footwork"]:
                    self.gem(side * 16, foot, LIGHT, 2)
            if a["Quickstep"] or (job == "Scout" and b.holy):
                self.shape(
                    LIGHT, (side * 14, foot), (side * 22, foot - 7), (side * 20, foot)
                )
            if a["Blast guard"] or a["Permafrost"] or job == "Warden":
                self.shape(
                    m, (side * 15, 2), (side * 23, -1), (side * 27, 6), (side * 17, 7)
                )
                if a["Blast guard"]:
                    self.gem(side * 21, 3, self.col, 2)
                if a["Permafrost"]:
                    self.shape(ICE, (side * 17, 3), (side * 22, -6), (side * 24, 4))
            if a["Frostbite"]:
                self.line(ICE, 6, (x - 3, y), (x + 3, y))
            if a["Shatter"]:
                self.shape(IRON, (x, y + 3), (x + side * 9, y), (x, y - 3))
            if a["Shock"]:
                self.line(GOLD, 2, (x - 4, y - 3), (x + 4, y - 3))
        if a["Quick fuse"]:
            self.gem(21, 12 + self.stride * 8, GOLD, 4)
            self.line(
                INK,
                1,
                (21, 12 + self.stride * 8),
                (18 + a["Quick fuse"] * 2, 9 + self.stride * 8),
            )
        if a["Heart iron"] or job in ("Knight", "Warden"):
            rank = a["Heart iron"]
            self.shape(
                GOLD if rank == 3 else m,
                (-14, 6),
                (14, 6),
                (11, 15),
                (0, 19),
                (-11, 15),
            )
            if rank:
                self.line("#4f617c", 4, (-10, 9), (0, 13), (10, 9))
            if rank >= 2:
                self.line(LIGHT, 2, (-11, 8), (0, 11), (11, 8))
            if rank == 3:
                self.line(GOLD, 2, (-13, 6), (-10, 14), (0, 17), (10, 14), (13, 6))
        if a["Bone ward"]:
            for x in (-9, -5, 5, 9):
                self.gem(x, 7, LIGHT, 1)
        if a["Blast size"] or job == "Demolitionist":
            self.gem(0, 10, GOLD if b.holy else RED, 4 if a["Blast size"] else 3)
        if a["Pulse"]:
            self.gem(6, 11, PURPLE, 2 + round(1 + math.sin(t * 6)))
        if a["Siphon"]:
            self.gem(-6, 11, RED, 3)
        if a["Afterglow"]:
            self.line(GOLD, 2, (-29, 13), (-26, 8), (-23, 13))
            self.gem(-26, 15, "#ff923f", 3 + a["Afterglow"])
        if a["Compass"]:
            self.gem(13, 11, GOLD, 2 + a["Compass"])
        if a["Loot Magnet"] or job == "Engineer" or a["Tripwire"]:
            self.line(LEATHER, 3, (-15, 16), (15, 16))
            if a["Loot Magnet"]:
                self.line(RED, 2, (-4, 14), (-4, 18), (4, 18), (4, 14))
            if a["Loot Magnet"] == 2:
                self.line(ICE, 2, (-4, 14), (4, 14))
            if a["Tripwire"]:
                self.line(LIGHT, 1, (-15, 14), (15, 18))
        if a["Capacity"]:
            for x in (-8, 8):
                self.gem(x, 16, INK, 3)
        if a["Scavenger"] or a["Prospector"]:
            self.gem(-15, 16, GOLD if a["Prospector"] else LEATHER, 4)
            if a["Scavenger"]:
                self.gem(-15, 16, GOLD, 2)
        for x, color, owned in [
            (16, GREEN, a["Glue"]),
            (24, RED, a["Satchel"]),
            (29, m if b.holy else PURPLE, job == "Alchemist"),
        ]:
            if owned:
                self.line(LIGHT, 3, (x, 11), (x, 16))
                self.gem(x, 17, color, 3)
        if a["Satchel"] == 2:
            self.gem(27, 12, RED, 2)
        if a["Amber"]:
            self.gem(-17, -9, "#ffa52c", 3)
        # One jewel per blessing on the brow band.
        for i, name in enumerate(sorted(b.blessings)):
            self.gem(-12 + 6 * (i % 5), -14 - 6 * (i // 5), BLESSING_COLORS[name], 2)
        self.insignia()
        for side in (-1, 1):
            foot = 21 - self.bounce + min(0, side * self.stride * 8)
            if a["Trail boots"]:
                self.line(LEATHER, 2, (side * 7, foot + 3), (side * 16, foot + 3))
            if a["Quickstep"]:
                self.gem(side * 19, foot - 2, ICE, 2)
        if b.holy and not b.void:
            self.line(GOLD, 2, (-7, 5), (0, 9), (7, 5))
            self.line(INK, 4, (0, 8), (0, 16))
            self.line(INK, 4, (-4, 11), (4, 11))
            self.line(LIGHT, 2, (0, 8), (0, 16))
            self.line(LIGHT, 2, (-4, 11), (4, 11))
            top = -43 if job == "Alchemist" else -38
            pg.draw.ellipse(
                self.s,
                GOLD,
                (*self.pt(-15, top + math.sin(t * 3)), 30 * self.k, 6 * self.k),
                2 * self.k,
            )

        for i in range(a["Blast size"]):
            self.gem(-12, 4 + 3*i, RED, 1)
        for i in range(a["Capacity"]):
            self.gem(12, 4 + 3*i, ICE, 1)
        if a["Vitality"]:
            self.gem(-7, 5, GREEN, 2)
        if a["Resilience"]:
            self.gem(7, 5, PURPLE, 2)
        if a["Shop refill"]:
            self.gem(0, 19, GOLD, 2)

    def insignia(self):
        # Permanent class fittings attach to the class silhouette.
        a = self.b.ranks
        for name, x, y, color in [
            ("Pierce", -15, -18, ICE),
            ("Starburst", -8, -18, GOLD),
            ("Overcharge", 8, -18, RED),
            ("Excavator", 15, -18, GOLD),
            ("Wide burst", -27, 9, RED),
            ("Clockwork", -24, -14, GOLD),
            ("Twin rigs", 24, -14, RED),
            ("Minefield", 11, 16, RED),
            ("Long barrel", -17, -23, IRON),
            ("Cold coil", 17, -23, ICE),
            ("Tempered edge", 29, -6, GOLD),
            ("Lunge", 25, 1, RED),
            ("Cleave", 21, 7, ICE),
            ("Parry", 0, -21, PURPLE),
            ("Transmute", -10, -22, RED),
            ("Distill", -5, -22, GREEN),
            ("Catalyst", 0, -22, GOLD),
            ("Deep freeze", 5, -22, ICE),
            ("Frost ring", 10, -22, PURPLE),
            ("Sanctuary", -22, 3, GOLD),
            ("Mending", -26, 8, GREEN),
            ("Bastion", -18, 8, ICE),
            ("Rebuke", -22, 15, RED),
            ("Bulwark", 0, -22, IRON),
        ]:
            if a[name]:
                self.gem(x, y, color, 2)
