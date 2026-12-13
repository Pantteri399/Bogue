import math, random
from array import array
from dataclasses import dataclass
from functools import lru_cache
import pygame as pg
from pygame._sdl2 import controller

DIR = (1, -1, 1j, -1j)
COLORS = ["#61e4ff", "#ff809a", "#ffda50", "#c49aff"]
INK = "#171932"
GOLD = "#ffdf55"
KEYS = {
    "WASD": (pg.K_d, pg.K_a, pg.K_s, pg.K_w),
    "Arrows": (pg.K_RIGHT, pg.K_LEFT, pg.K_DOWN, pg.K_UP),
}


@dataclass
class Player:
    pos: complex
    alive: bool = True
    radius: int = 2
    capacity: int = 1
    speed: float = 0.16
    wait: float = 0


@lru_cache(None)
def tone(freq):
    data = array(
        "h",
        (
            int(3500 * (1 - i / 6000) * math.sin(freq * i * 0.00014))
            for i in range(6000)
        ),
    )
    return pg.mixer.Sound(buffer=data)


class Game:
    def __init__(self):
        self.seats = []
        self.wins = [0] * 4
        self.mute = False
        self.board()
        self.mode = "Lobby"

    def sound(self, f):
        if not self.mute and pg.mixer.get_init():
            tone(f).play()

    def board(self):
        self.players = [Player(z) for z in (0, 12 + 8j, 12, 8j)]
        self.floor = {
            x + y * 1j for x in range(13) for y in range(9) if not (x % 2 and y % 2)
        }
        self.crates = {
            z
            for z in self.floor
            if min(z.real, 12 - z.real) + min(z.imag, 8 - z.imag) >= 3
            and random.random() < 0.54
        }
        self.bombs = {}
        self.fire = {}
        self.items = {}
        self.time = 90
        self.result = ""

    def start(self, device="WASD"):
        if self.mode == "Playing":
            self.mode = "Paused"
        else:
            if self.mode == "Finished":
                self.board()
            if not self.seats:
                self.seats.append(device)
            self.mode = "Playing"
        self.sound(800)

    def action(self, device):
        if self.mode == "Lobby":
            if device in self.seats:
                self.seats.remove(device)
            elif len(self.seats) < 4:
                self.seats.append(device)
            self.sound(620)
        elif self.mode == "Playing" and device in self.seats:
            self.drop(self.seats.index(device))

    def drop(self, i):
        p = self.players[i]
        if (
            p.alive
            and p.pos not in self.bombs
            and sum(b[0] == i for b in self.bombs.values()) < p.capacity
        ):
            self.bombs[p.pos] = (i, self.time - 2.1, p.radius)
            self.sound(320)

    def reach(self, z, r):
        cells = {z}
        for d in DIR:
            for j in range(1, r + 1):
                m = z + j * d
                if m not in self.floor:
                    break
                cells.add(m)
                if m in self.crates:
                    break
        return cells

    def free(self, z):
        return z in self.floor and z not in self.crates and z not in self.bombs

    def bot(self, i):
        p = self.players[i]
        danger = set(self.fire)
        for z, (_, _, r) in self.bombs.items():
            danger.update(self.reach(z, r))
        targets = self.crates | {q.pos for q in self.players if q.alive and q != p}
        escape = p.pos in danger
        # Breadth-first search keeps the first move on each candidate route.
        queue = [(p.pos, 0)]
        seen = {p.pos}
        for z, first in queue:
            if z not in danger:
                if escape or z in self.items:
                    return first
                if self.reach(z, p.radius) & targets:
                    if not first:
                        self.drop(i)
                    return first
            for d in random.sample(DIR, 4):
                m = z + d
                if (
                    self.free(m)
                    and m not in seen
                    and m not in self.fire
                    and (escape or m not in danger)
                ):
                    queue.append((m, first or d))
                    seen.add(m)
        return 0

    def tick(self, dt, moves):
        if self.mode != "Playing":
            return
        self.time -= dt
        self.fire = {z: v - dt for z, v in self.fire.items() if v > dt}
        pending = [z for z, (_, due, _) in self.bombs.items() if self.time <= due]
        while pending:
            z = pending.pop()
            if z not in self.bombs:
                continue
            self.sound(110)
            for m in self.reach(z, self.bombs.pop(z)[2]):
                self.fire[m] = 0.38
                self.items.pop(m, None)
                if m in self.crates:
                    self.crates.remove(m)
                    if random.random() < 0.45:
                        self.items[m] = random.choice(["+", "R", ">>"])
                if m in self.bombs:
                    pending.append(m)
        for i, p in enumerate(self.players):
            if not p.alive:
                continue
            p.wait -= dt
            if p.wait <= 0 and p.pos not in self.fire:
                cpu = i >= len(self.seats)
                d = self.bot(i) if cpu else moves.get(self.seats[i], 0)
                if d and self.free(p.pos + d):
                    p.pos += d
                    p.wait = p.speed + (0.09 if cpu else 0)
                elif cpu:
                    p.wait = 0.11
            if p.pos in self.fire:
                p.alive = False
                continue
            item = self.items.pop(p.pos, None)
            if item:
                self.sound(1050)
            if item == "+":
                p.capacity += 1
            if item == "R":
                p.radius += 1
            if item == ">>":
                p.speed = max(0.08, p.speed - 0.025)
        alive = [i for i, p in enumerate(self.players) if p.alive]
        if len(alive) < 2 or self.time <= 0:
            self.mode = "Finished"
            self.result = "Draw!"
            if len(alive) == 1:
                self.wins[alive[0]] += 1
                self.result = f"Player {alive[0] + 1} wins!"
            self.sound(940)


@lru_cache(None)
def font(size):
    return pg.font.Font(None, size)


def draw(s, g, pads):
    def box(color, x, y, w, h, r=8):
        pg.draw.rect(s, color, (x, y, w, h), border_radius=r)

    def dot(color, x, y, r):
        pg.draw.circle(s, color, (x, y), r)

    def text(msg, x, y, size=25, color="white"):
        im = font(size).render(str(msg), True, color)
        s.blit(im, im.get_rect(center=(x, y)))

    s.fill(INK)
    text("BOGUE", 122, 53, 71, "#e9694b")
    text("BOGUE", 122, 49, 71, GOLD)
    text("M E A D O W    M A Y H E M", 432, 49, 23, "#b7b9df")
    t = max(0, math.ceil(g.time))
    text(f"{t // 60}:{t % 60:02}", 732, 49, 45)
    box("#080e22", 16, 88, 796, 556, 16)

    def xy(z):
        return int(54 + 60 * z.real), int(124 + 60 * z.imag)

    for a in range(13):
        for b in range(9):
            z = a + b * 1j
            x, y = xy(z)
            box("#79ce86" if (a + b) % 2 else "#70c47e", x - 30, y - 30, 60, 60, 0)
            if (a + 3 * b) % 5 == 0:
                for j in (-3, 3):
                    dot("#fff4ab", x + 16 + j, y + 15, 3)
                dot("#ffbb48", x + 16, y + 15, 2)
            if z not in g.floor:
                box("#343e63", x - 29, y - 29, 58, 59, 12)
                box("#65799b", x - 27, y - 29, 54, 51, 10)
                box("#98aec4", x - 25, y - 27, 50, 42, 9)
                box("#c9dce6", x - 19, y - 23, 26, 4)
                pg.draw.polygon(
                    s,
                    "#788dad",
                    [(x, y - 15), (x + 10, y - 5), (x, y + 5), (x - 10, y - 5)],
                )
            elif z in g.crates:
                box("#954b31", x - 26, y - 25, 52, 54)
                box("#ffb350", x - 24, y - 24, 48, 46)
                box("#c4713d", x - 18, y - 18, 36, 34, 2)
                for k in (-1, 1):
                    pg.draw.line(
                        s, "#ffda80", (x - 18, y - 18 * k), (x + 18, y + 18 * k), 7
                    )
            if z in g.items:
                dot(INK, x, y, 21)
                dot(GOLD, x, y - 2, 18)
                text(g.items[z], x, y, 25, INK)
            if z in g.bombs:
                dot(INK, x, y + 4, 22)
                dot("#888fc4", x - 7, y - 3, 5)
                dot("#ff6242", x + 9, y - 18, 7)
            if z in g.fire:
                for r, col in [(31, "#ff7547"), (24, GOLD), (14, "#fffada")]:
                    dot(col, x, y, r)
    for i, p in enumerate(g.players):
        col = COLORS[i]
        if p.alive:
            x, y = xy(p.pos)
            box("#407e62", x - 23, y + 16, 46, 12)
            y += int(2 * math.sin(pg.time.get_ticks() / 200 + i))
            for j in (-14, 14):
                dot(INK, x + j, y - 16, 11)
                dot(col, x + j, y - 16, 8)
                dot(INK, x + j, y + 16, 8)
                dot(col, x + j, y + 16, 5)
            box(INK, x - 25, y - 20, 50, 40, 16)
            box(col, x - 22, y - 17, 44, 34, 14)
            box(INK, x - 17, y - 10, 34, 21, 10)
            for j in (-7, 7):
                box("white", x + j - 2, y - 5, 5, 10)
            if p.pos in g.bombs:
                dot("#ff5326", x + 17, y - 15, 7)
        h = 197 + i * 55
        box("#303254", 834, h - 23, 262, 46)
        text(f"P{i + 1}", 862, h, 26, col)
        name = g.seats[i] if i < len(g.seats) else "CPU"
        text(name if p.alive else "OUT", 958, h)
        text(g.wins[i], 1066, h, 26, GOLD)
    text(g.result or g.mode, 965, 65, 41, GOLD)
    text(f"{len(pads)} gamepads connected", 965, 108, 23)
    text("PLAYER           INPUT            WINS", 965, 153, 19, "#b7b9df")
    box(GOLD, 834, 416, 262, 52, 12)
    text(
        {
            "Lobby": "Start battle",
            "Paused": "Resume",
            "Finished": "Rematch",
            "Playing": "Pause",
        }[g.mode],
        965,
        442,
        30,
        INK,
    )
    text("Enter / Start", 965, 492, 24)
    text("Join or drop", 965, 534, 25, GOLD)
    for i, line in enumerate(
        [
            "WASD   +   Space",
            "Arrows   +   Right Shift",
            "Stick / D-pad   +   A / Cross",
        ]
    ):
        text(line, 965, 562 + i * 27, 22)
    text("+  Capacity       R  Range       >>  Speed", 242, 679, 23)
    text(
        "F2  Reset lobby          M  Sound " + ("off" if g.mute else "on"),
        890,
        679,
        23,
        "#c7cbea",
    )
    if g.mode in ("Paused", "Finished"):
        box(INK, 206, 315, 416, 100, 18)
        text(g.result or g.mode, 414, 353, 44, GOLD)
        text("Enter / Start to continue", 414, 389, 23)


def direction(pad):
    for button, d in zip((14, 13, 12, 11), DIR):
        if pad.get_button(button):
            return d
    x, y = pad.get_axis(0), pad.get_axis(1)
    if max(abs(x), abs(y)) < 13500:
        return 0
    return (1 if x > 0 else -1) if abs(x) > abs(y) else (1j if y > 0 else -1j)


def main():
    font.cache_clear()
    tone.cache_clear()
    pg.mixer.pre_init(44100, -16, 1)
    pg.init()
    try:
        controller.init()
    except pg.error as exc:
        print("Controller support unavailable:", exc)
    pg.display.set_caption("Bogue")
    try:
        screen = pg.display.set_mode((1120, 710), pg.SCALED)
    except (pg.error, RuntimeError) as exc:
        print("Using standard window:", exc)
        screen = pg.display.set_mode((1120, 710))
    clock = pg.time.Clock()
    game = Game()
    pads = {}
    held = []
    while True:
        dt = min(0.06, clock.tick(60) / 1000)
        for e in pg.event.get():
            if e.type == pg.QUIT:
                pg.quit()
                return
            if e.type == pg.CONTROLLERDEVICEADDED:
                try:
                    pad = controller.Controller(e.device_index)
                except (pg.error, IndexError) as exc:
                    print("Could not open controller:", exc)
                    continue
                label = next(
                    f"Pad {i}"
                    for i in range(1, len(pads) + 2)
                    if all(v[0] != f"Pad {i}" for v in pads.values())
                )
                pads[pad.id] = (label, pad)
            if e.type == pg.CONTROLLERDEVICEREMOVED:
                old = pads.pop(e.instance_id, None)
                if old and old[0] in game.seats:
                    if game.mode == "Playing":
                        game.start()
                    if game.mode == "Lobby":
                        game.action(old[0])
            if e.type == pg.CONTROLLERBUTTONDOWN and e.instance_id in pads:
                name = pads[e.instance_id][0]
                if e.button == 0:
                    game.action(name)
                if e.button == 6:
                    game.start(name)
            if e.type == pg.WINDOWFOCUSLOST:
                held.clear()
                if game.mode == "Playing":
                    game.start()
            if (
                e.type == pg.MOUSEBUTTONDOWN
                and e.button == 1
                and pg.Rect(834, 416, 262, 52).collidepoint(e.pos)
            ):
                game.start()
            if e.type == pg.KEYUP and e.key in held:
                held.remove(e.key)
            if e.type == pg.KEYDOWN and e.key not in held:
                held.append(e.key)
                if e.key == pg.K_SPACE:
                    game.action("WASD")
                if e.key == pg.K_RSHIFT:
                    game.action("Arrows")
                if e.key == pg.K_RETURN or (
                    e.key == pg.K_ESCAPE and game.mode in ("Playing", "Paused")
                ):
                    game.start()
                if e.key == pg.K_F2:
                    game = Game()
                if e.key == pg.K_m:
                    game.mute = not game.mute
        moves = {name: direction(pad) for name, pad in pads.values() if pad.attached()}
        for name, keys in KEYS.items():
            moves[name] = next(
                (DIR[keys.index(k)] for k in reversed(held) if k in keys), 0
            )
        game.tick(dt, moves)
        draw(screen, game, pads)
        pg.display.flip()


if __name__ == "__main__":
    main()
