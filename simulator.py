"""Standalone Rogue map and Forge sandbox. Run with python simulator.py."""
from types import SimpleNamespace
import pygame as pg

import bogue
import chambers
import character
import encounters
import forge
import rogue

INK = "#15151f"
PANEL = "#262635"
GOLD = "#ffda79"
TEXT = "#fff4dd"
MINT = "#70e5c4"
MUTED = "#b9b8cb"
JOBS = list(forge.CLASSES)


def generate(number, difficulty):
    run = SimpleNamespace(
        round=number, g=SimpleNamespace(level=difficulty), foes=[],
        defeated={name for name, data in encounters.BOSSES.items() if data[0] < number},
    )
    return chambers.Chambers(run, rogue.Enemy)


class Lab:
    def __init__(self):
        self.number = self.level = self.difficulty = 1
        self.job = self.page = self.ascension = 0
        self.build = rogue.Build(None)
        self.shop = False
        self.buttons = []
        self.roll()

    def roll(self):
        if self.shop:
            self.build.job = JOBS[self.job]
            if self.build.job == "Demolitionist":
                self.build.ranks["Blast guard"] = 1
            forge.begin(self.build, self.number, merchant=True)
        else:
            self.map = generate(self.number, self.difficulty)
            self.image = overview(self.map)

    def change(self, field, delta, low, high):
        value = low + (getattr(self, field) + delta - low) % (high - low + 1)
        setattr(self, field, value)
        if field == "job":
            self.page = 0
            if self.build.job == "Demolitionist":
                self.build.ranks.pop("Blast guard", None)
            for name, *_ in sum(forge.EXTRA.values(), []):
                self.build.ranks.pop(name, None)
        self.build.level = self.level
        self.build.holy = self.ascension > 0
        self.build.void = self.ascension == 2
        if field != "page":
            self.roll()

    def rank(self, name, cap, delta):
        ranks = self.build.ranks
        ranks[name] = (ranks[name] + delta) % (cap + 1)
        if ranks[name] and name in forge.REQUIRES:
            ranks[forge.REQUIRES[name]] = 1
        for child, parent in forge.REQUIRES.items():
            if not ranks[parent]:
                ranks.pop(child, None)
        self.roll()

    def draw(self, screen):
        self.buttons.clear()
        screen.fill(INK)

        def label(msg, x, y, color=TEXT, size=23):
            screen.blit(pg.font.Font(None, size).render(str(msg), True, color), (x, y))

        def button(msg, x, y, w, action, active=False, reverse=None):
            rect = pg.Rect(x, y, w, 34)
            self.buttons.append((rect, action, reverse))
            pg.draw.rect(screen, GOLD if active else "#39394d", rect, border_radius=6)
            label(msg, x + 10, y + 9, INK if active else TEXT, 21)

        def selector(field, title, x, y, w, low, high):
            button("<", x, y, 32, lambda: self.change(field, -1, low, high))
            label(title, x + 43, y + 8)
            button(">", x + w - 32, y, 32, lambda: self.change(field, 1, low, high))

        def switch():
            self.shop = not self.shop
            self.roll()

        label("BOGUE   /   TEST LAB", 26, 25, GOLD, 30)
        button("Map" if self.shop else "Shop & stats", 265, 17, 138, switch)
        selector("number", f"Round {self.number}", 438, 17, 178, 1, 30)
        selector("difficulty", f"Difficulty {self.difficulty + 1}", 650, 17, 184, 0, 3)
        button("Generate shop" if self.shop else "Generate map", 857, 17, 190, self.roll, True)
        if not self.shop:
            pg.draw.rect(screen, PANEL, (20, 68, 817, 624), border_radius=12)
            screen.blit(self.image, self.image.get_rect(center=(428, 380)))
            label(f"{len(self.map.rooms)} rooms", 863, 105, GOLD, 32)
            label(f"{self.map.shortest} before final", 863, 130, MUTED, 20)
            label("Gold    Doors", 863, 155, GOLD)
            label("Mint    Start", 863, 188, MINT)
            label("Red     Final room", 863, 221, "#ff8585")
            label("Blue    Hall", 863, 254, "#8bc4ff")
            label("Tan      Crates", 863, 287, "#dfae79")
            label("Lilac   Secret", 863, 320, "#d5a5ff")
            for i, secret in enumerate(self.map.vaults):
                label(f"{secret.room}   {secret.kind}", 863, 345+i*19, MUTED, 19)
            label("Room details", 863, 410, GOLD)
            rect = self.image.get_rect(center=(428, 380))
            x, y = pg.mouse.get_pos()
            scale = map_scale(self.map)
            tile = (x - rect.x) / scale + self.map.left - 1, (y - rect.y) / scale - 1
            for room in self.map.rooms.values():
                if room.bounds.collidepoint(tile):
                    label(f"Room {room.number}", 863, 442)
                    label("Hall" if room.hall else room.style, 863, 474, MINT)
                    label(room.layout, 863, 570, GOLD)
                    label(room.profile, 863, 602, MUTED)
                    if room.number in self.map.ends:
                        label("Dead end", 863, 634, MINT)
                    label(f"Threat   {room.budget}", 863, 506, MUTED)
                    label(f"Enemies   {len(room.guards)+len(room.pending)}", 863, 538, MUTED)
                    break
            else:
                label("Hover over a room", 863, 442, MUTED)
            return
        b = self.build
        pg.draw.rect(screen, PANEL, (535, 130, 525, 526), border_radius=12)
        selector("job", b.job, 25, 77, 255, 0, len(JOBS)-1)
        selector("level", f"Level {self.level}", 310, 77, 180, 1, 100)
        selector("ascension", ["Normal", "Holy", "Void"][self.ascension], 520, 77, 186, 0, 2)
        button("Reset upgrades", 750, 77, 165, self.reset)
        pool = forge.EXTRA[b.job] + forge.BASE
        pages = (len(pool) + 19) // 20
        selector("page", f"Upgrades    {self.page+1} / {pages}", 25, 143, 260, 0, pages-1)
        label("Click +1   /   Right click -1", 303, 152, MUTED, 20)
        for i, (name, _, cap, _) in enumerate(pool[self.page*20:self.page*20+20]):
            rank = b.ranks[name]
            button(f"{name}   {rank}/{cap}", 25 + i//10*252, 190+i%10*42, 244,
                   lambda n=name, c=cap: self.rank(n, c, 1), rank > 0,
                   lambda n=name, c=cap: self.rank(n, c, -1))
        label("FORGE   /   CURRENT STOCK", 556, 150, GOLD)
        for i, (name, desc, _, cost) in enumerate(b.offers):
            y = 185 + i*48
            label(name, 556, y)
            label(" + ".join(f"{v} {k}" for k, v in forge.price(b, name, cost).items()), 825, y, MINT, 20)
            label(desc, 556, y+20, MUTED, 19)
        p = bogue.Player(0)
        b.apply(p)
        run = SimpleNamespace(threat=encounters.threat(self.number, self.difficulty))
        label(f"STATS   /   {b.maxhp:g} HP    {p.capacity} bombs    {p.dash_max} dashes", 556, 490, GOLD)
        label("Damage per hit before defenses", 556, 522, MUTED)
        for i, (name, damage) in enumerate(character.attacks(run, b)):
            label(f"{name}    {round(damage, 2):g}", 556+i//3*256, 555+i%3*32, MINT)
        label("Changing a setting rolls new stock. Generate again to compare the same build.", 25, 678, MUTED)

    def reset(self):
        self.build.ranks.clear()
        self.roll()


def map_scale(m):
    return min(815 / (m.right - m.left + 2), 610 / (m.height + 2))


def overview(m):
    scale = map_scale(m)
    image = pg.Surface((round((m.right-m.left+2)*scale), round((m.height+2)*scale)))
    image.fill(PANEL)

    def paint(tiles, color):
        for z in tiles:
            x, y = z.real - m.left + 1, z.imag + 1
            pg.draw.rect(image, color, (round(x*scale), round(y*scale),
                         max(1, round((x+1)*scale)-round(x*scale)),
                         max(1, round((y+1)*scale)-round(y*scale))))

    paint(m.run.g.floor, "#49495b")
    for i, room in m.rooms.items():
        color = MINT if i == 1 else "#ff8585" if i == m.last else "#8bc4ff" if room.hall else "#62637a"
        paint(room.floor, color)
        paint(room.boxes, "#dfae79")
    paint(m.secret_tiles, "#d5a5ff")
    for door in m.doors:
        paint(door.tiles, GOLD)
    return image


def main():
    pg.init()
    screen = pg.display.set_mode((1080, 720), pg.SCALED | pg.RESIZABLE)
    pg.display.set_caption("Bogue / Test Lab")
    lab = Lab()
    while True:
        lab.draw(screen)
        pg.display.flip()
        event = pg.event.wait()
        if event.type == pg.QUIT or event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE:
            break
        if event.type == pg.MOUSEBUTTONDOWN:
            for rect, action, reverse in lab.buttons:
                if rect.collidepoint(event.pos):
                    if event.button == 1:
                        action()
                    elif event.button == 3 and reverse:
                        reverse()
                    break
    pg.quit()


if __name__ == "__main__":
    main()
