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


def rays(n, angle=0):
    for i in range(n):
        a = angle + math.tau*i/n
        yield complex(math.cos(a), math.sin(a))


def point(z):
    return round(z.real), round(z.imag)


def silk(s, center, radius, growth):
    c = complex(*center)
    tips = [d*radius for d in rays(11, .13)]
    for tip in tips:
        pg.draw.aaline(s, "#ded6fa", center, point(c+tip*growth))
    for j in range(1, 6):
        scale = growth*j/5
        for a,b in zip(tips, tips[1:]+tips[:1]):
            strand = [point(c+scale*(a+(b-a)*t)*(1-.13*math.sin(math.pi*t)))
                      for t in (0,.25,.5,.75,1)]
            pg.draw.aalines(s, "#c8bddf", False, strand)
        pg.draw.circle(s, IVORY, point(c+scale*tips[j*2]), 2)


def impact(s, center, radius, progress, color, kind):
    c = complex(*center)
    teeth = kind in ("Snap", "Fang trap")
    for j,d in enumerate(rays(16)):
        tip = radius * (.74 if teeth else .91)
        root = c + d*radius
        pg.draw.polygon(s, IVORY if teeth else color,
                        [point(root+d*5j), point(c+d*tip), point(root-d*5j)])
        if j%2 == 0:
            z = c+d*radius*(1-progress)
            pg.draw.line(s, GOLD, point(z), point(z+d*8), 3)
    if kind in ("Dig","Erupt","Sinkhole","Leap","Ritual slam","Merge","Slam"):
        for d in rays(7):
            pg.draw.lines(s, "#ffa36b", False, [point(c+d*radius*progress*t)
                          for t in (.1,.38+.1j,.6-.04j,.89)], 3)


def lob(s, origin, target, progress):
    z = origin + (target-origin)*progress
    x,y = point(z)
    pg.draw.ellipse(s, "#231622", (x-15,y-6,30,12))
    y -= round(105*4*progress*(1-progress))
    pg.draw.lines(s, "#ce975b", False, [(x,y-13),(x+3,y-25),(x+13,y-28)], 4)
    for d in rays(6, progress*15):
        pg.draw.line(s, GOLD, (x+13,y-28), point(complex(x+13,y-28)+d*9), 2)
    pg.draw.circle(s, INK, (x,y), 19)
    pg.draw.circle(s, "#4e4656", (x,y), 16)
    pg.draw.circle(s, "#bfbaca", (x-6,y-6), 5)
    pg.draw.arc(s, RED, (x-14,y-14,28,28), 3.6,6,4)


def missile(s, center, velocity, kind, clock):
    c = complex(*center)
    d = velocity / (abs(velocity) or 1)
    color = {"Spider":"#a2ed59", "Necromancer":"#70ffbc", "Charger":"#ffa649",
             "Big Demon":"#ff562b", "Wisp":"#87ecff", "Bat":"#e6a1ff",
             "Shield Skeleton":"#ffd28c", "Pack Howler":"#ffdebc"}.get(kind, "#e29bfc")
    for j in range(5,0,-1):
        pg.draw.circle(s,color,point(c-d*j*6+d*3j*math.sin(clock*20+j)),7-j)
    if kind in ("Bat","Pack Howler"):
        for j in range(3):
            pg.draw.lines(s,color,False,[point(c+d*(a-6*j)) for a in (-13j,8,13j)],3)
    elif kind in ("Spider","Big Demon"):
        pg.draw.circle(s,color,center,12)
        pg.draw.circle(s,IVORY,point(c-4j),4)
    else:
        pg.draw.polygon(s,color,[point(c+d*a) for a in (17,10j,-11,-10j)])
        pg.draw.line(s,IVORY,point(c-d*7),point(c+d*11),4)


def tells(r, s, xy):
    for f in r.fields:
        center = xy(f.pos)
        rad = round(f.radius*60)
        if f.kind == "Web":
            silk(s, center, rad, 1)
            continue
        if f.kind == "Skill":
            ring(s, center, rad, GOLD if f.source and f.source.build.holy else "#7affd9")
            continue
        color = {"Ice":"#80eeff","Bolt":"#d7abff","Pull":IVORY}.get(f.kind,RED)
        impact(s, center, rad, max(0,1-f.delay/1.6), color, f.kind)
        if f.delay > 0:
            continue
        for j,d in enumerate(rays(12, r.elapsed if f.kind=="Pull" else 0)):
            z = complex(*center)+d*rad*(.45+.32*math.sin(j*8+r.elapsed*4))
            if f.kind == "Pull":
                pg.draw.lines(s, IVORY, False, [point(z+d*t) for t in (9+6j,0,9-6j)],3)
            elif f.kind in ("Ice","Bolt"):
                pg.draw.lines(s, color, False, [point(z+d*t) for t in (-12,4j,6-4j,15)],3)
            elif f.kind != "Slam":
                pg.draw.polygon(s, RED, [point(z-8),point(z-1j*(20+j%4*5)),point(z+8)])
                pg.draw.circle(s,GOLD,point(z),5)
    for e in r.foes:
        if not e.cast:
            continue
        start = complex(*xy(e.pos))
        progress = min(1,max(0,1-e.timer/e.duration))
        rad = round(e.area*60)
        if e.cast == "Web":
            silk(s,xy(e.mark),rad,progress)
            pg.draw.aaline(s,IVORY,point(start),xy(e.pos+(e.mark-e.pos)*progress))
        elif e.cast in ("Swing","Bash"):
            color = "#ff69c7" if e.kind == "Void Sentry" else RED
            arc = [e.facing*complex(math.cos(i*math.pi/48),math.sin(i*math.pi/48))
                   for i in range(-24,25)]
            pg.draw.lines(s,color,True,[point(start+d*rad) for d in arc],4)
            pg.draw.lines(s,GOLD,False,[point(start+d*rad*progress) for d in arc],3)
        elif e.cast in ("Dive","Rush","Charge","Orb","Flame shot"):
            for j in range(6):
                z = start+e.facing*abs(e.mark-e.pos)*60*((j+progress)/6)
                pg.draw.lines(s,RED,False,[point(z+e.facing*t) for t in (-10+13j,0,-10-13j)],4)
        elif e.cast.startswith("Bones") or e.cast in ("Solar fan","Crossfire","Pulse","Bone fan","Fireballs") or (
                getattr(e,"special",False) and not hasattr(e,"targets")):
            directions = rays(8,progress*(.25 if e.cast.endswith("CW") and not e.cast.endswith("CCW") else -.25)) if e.cast.startswith("Bones") else e.rays
            for d in directions:
                pg.draw.aaline(s, RED, point(start), point(start+d*240))
                z = start+d*(28+190*progress)
                pg.draw.polygon(s,GOLD,[point(z+d*t) for t in (10,-6+5j,-6-5j)])
        elif e.cast == "Howl":
            for j in range(3):
                radius = int(rad*((progress+j/3)%1))+1
                ring(s,point(start),radius,IVORY)
        elif e.cast != "Vents":
            targets = e.targets if getattr(e,"special",False) else [e.mark]
            for target in targets:
                dest = complex(*xy(target))
                impact(s,point(dest),rad,progress,RED,e.cast)
                if e.cast in ("Lob","Carpet blast"):
                    lob(s,start,dest,progress)
                elif e.cast in ("Revive","Dig"):
                    for i in range(12):
                        z = start+(dest-start)*((progress+i/12)%1)
                        pg.draw.circle(s,"#87ffc0" if e.cast=="Revive" else "#b67e51",
                                       point(z+8j*math.sin(i*2)),5)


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
