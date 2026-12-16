"""Adapter for the original Bogue engine. Each browser advances the host's ordered input frames."""
import json
import math
import random
import zlib

import pygame as pg
import bogue
import character
import forge
import saves

pg.font.init()
# SDL writes straight into the RGBA memory shared with the browser.
# Keep the owner alive and avoid a full-frame tobytes conversion on each draw.
def framebuffer(width):
    data = bytearray(width * 720 * 4)
    return data, pg.image.frombuffer(data, (width, 720), "RGBA")


buffers = {}
corners = bogue.SPAWNS
extra = (10, 10+14j, 6j, 20+6j, 6+8j, 14+8j)
palette = bogue.COLORS[:4] + ["#77caff", "#ff98d1", "#b0e57c", "#ffa259", "#d5ecff", "#df72ff"]
sounds = []
held = {}


def start(config, local_id):
    global g, focus, seats
    cfg = json.loads(config)
    seats = cfg["seats"]
    focus = seats.index(local_id)
    random.seed(cfg["seed"])
    bogue.SPAWNS = corners + extra[:max(0, len(seats)-4)]
    bogue.COLORS = palette
    sounds.clear()
    held.clear()
    g = bogue.Game()
    g.sound = sounds.append
    g.seats = [f"P{i+1}" for i in range(len(seats))]
    g.wins = [0] * len(g.players)
    g.level = cfg["level"]
    g.rogue = cfg["mode"] == "Rogue"
    if cfg.get("save"):
        g.checkpoint = json.loads(cfg["save"])
        if not saves.valid(g.checkpoint, max_players=10):
            raise ValueError("Invalid checkpoint")
        g.level = g.checkpoint["difficulty"]
    g.start()
    if g.run and len(seats) > 1:
        g.run.fits_camera = lambda player, dest: True
    return status()


def inventory():
    return json.dumps(character.inventory(g.run, g.run.builds[focus]))


def checkpoint():
    saves.save(g.run)
    return saves.SLOT.read_text(encoding="utf8")


def choose(i, n):
    if g.mode != "Shop" or type(n) is not int:
        return
    b = g.run.builds[i]
    if n == -1 and not g.run.choosing_classes:
        forge.shop_command(g, b, "done")
    elif n == -2:
        forge.shop_command(g, b, "reroll")
    elif not b.ready and 0 <= n < len(b.offers):
        b.choice = n
        # The touch list shows final prices immediately, without a timed preview.
        if b.stage == "Shop":
            b.reveal_order.clear()
        forge.shop_command(g, b, "buy")


def advance(raw):
    for inputs, choices in json.loads(raw):
        if g.mode == "Shop":
            for i, n in choices:
                choose(i, n)
            continue
        if g.mode != "Playing":
            break
        moves = {}
        if g.run:
            g.run.buttons.clear()
        for i, (x, y, drop, dash, skill) in enumerate(inputs):
            seat = g.seats[i]
            moves[seat] = complex(x, y)
            prev = held.get(i, (False, False))
            if drop and not prev[0]:
                g.action(seat)
            if dash and not prev[1] and g.run:
                g.dash_requests.add(seat)
            if skill and g.run:
                g.run.buttons.add(seat)
            held[i] = drop, dash
        before = [p.cool for p in g.players] if g.run else []
        g.tick(1/30, moves)
        for old, p in zip(before, g.players):
            if p.cool > old:
                p.skill_duration = p.cool
    return status()


def camera_origin():
    r = g.run
    if not r:
        return 0, 0
    if r.dimension or len(seats) == 1:
        return r.left, r.top
    actor = g.players[focus]
    if not actor.alive and r.alive():
        actor = r.alive()[0]
    return actor.pos.real - 10, actor.pos.imag - 7


def summary(p, i):
    data = dict(id=seats[i] if i < len(seats) else -i, x=p.pos.real, y=p.pos.imag,
                hp=getattr(p, "hp", 1) if p.alive else 0, cap=p.capacity, range=p.radius,
                dash=p.dash_recovery if not p.dash_charges else 0, skill=getattr(p, "cool", 0))
    if g.run:
        b = p.build
        data.update(job=b.job, level=b.level, charges=p.dash_charges,
                    skillDuration=getattr(p, "skill_duration", p.cool),
                    dashDuration=p.dash_cooldown,
                    dashRemaining=p.dash_recovery if p.dash_charges < p.dash_max else 0)
    return data


def status():
    r = g.run
    data = dict(mode="Rogue" if r else "Classic", phase={"Finished":"end", "Playing":"play",
                "Shop":"shop"}[g.mode], title=g.result, time=g.time, bombs=len(g.bombs),
                players=[summary(p, i) for i, p in enumerate(g.players)], sounds=sounds[:8])
    sounds.clear()
    left, top = camera_origin()
    # Pixel origin and scale of the 882 x 630 arena in bogue.draw.
    shake = r.shake * 8 if r else 0
    dx = round(shake * math.sin(119 * r.elapsed)) if r else 0
    dy = round(shake * math.cos(87 * r.elapsed)) if r else 0
    data["origin"] = [50 + dx - left * 42, 83 + dy - top * 42]
    if r:
        m = r.map
        b = r.builds[focus]
        data.update(level=r.round, rooms=len(m.rooms), opened=len(m.order), keys=m.keys,
                    hint=r.hint if r.hint_time > 0 else "", bag=b.bag, blessings=b.blessings,
                    ranks=b.ranks, xp=b.xp, threshold=b.threshold, threat=r.threat)
        if g.mode == "Shop":
            data.update(stage=b.stage, ready=b.ready, message=b.message,
                        merchant=b.merchant, refresh=getattr(b, "refresh", False),
                        offers=[(name, desc, forge.price(b, name, cost))
                                for name, desc, _, cost in b.offers])
    return json.dumps(data)


def digest():
    # Detect incompatible game states without transferring Python objects.
    positions = [(p.pos, p.alive, getattr(p, "hp", 0)) for p in g.players]
    foes = [(e.pos, e.kind, e.hp) for e in g.run.foes] if g.run else []
    return zlib.crc32(repr((g.mode, g.time, positions, foes, len(g.crates),
                           random.getstate()[1][-1])).encode())


def paint(compact=False, fast=False):
    width = 920 if compact else 1280
    if width not in buffers:
        buffers[width] = framebuffer(width)
    pixels, surface = buffers[width]
    r = g.run
    camera = r and (r.left, r.top)
    state = random.getstate()
    try:
        if r:
            r.left, r.top = camera_origin()
        bogue.draw(surface, g, {}, compact=compact, fast=fast)
        return pixels
    finally:
        if r:
            r.left, r.top = camera
        random.setstate(state)
