"""Standalone Rogue map and Forge sandbox. Run with python simulator.py."""
from types import SimpleNamespace
from collections import Counter
import pygame as pg

import bogue
import chambers
import character
import encounters
import forge
import rogue
import vault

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


def expected_coins(room):
    if room.hall:
        return 0
    rules = room.rules
    base = sum(p*v for p, v in zip(rules.odds, (7.5, 14.5, 22.5)))/100
    threat = encounters.threat(room.round_number, room.level)
    return (base * rules.loot * (2 if rules.kind == "Golden" else 1)
            * vault.chest_multiplier(threat, room.round_number) * (1.5 if room.level == 3 else 1))


def breakdown(room):
    """Include scheduled reinforcements, using the game's actual stat calculation."""
    rules = room.rules
    enemies = list(room.guards)
    specs = room.pending + rules.extra + [s for wave in rules.waves for s in wave]
    specs += [encounters.Spawn(room.add)] * (room.reserve // encounters.BASE[room.add])
    for spec in specs:
        e = rogue.Enemy(spec.kind, 0, rarity=spec.rarity, modifier=spec.modifier)
        if e.echo:
            encounters.scale_boss(e, room.round_number, room.level)
        rules.adjust(e)
        enemies.append(e)
    return Counter((e.kind, e.rarity, e.maxhp, e.power) for e in enemies)


class Batch:
    """Advance one real map per frame so controls remain available during a run."""
    def __init__(self):
        self.count = self.rooms = self.combat = self.depth = self.budget = 0
        self.scale = self.coins = 0
        self.types = Counter()
        self.sizes = Counter()

    def sample(self, m):
        self.count += 1
        self.rooms += len(m.rooms)
        self.sizes[len(m.rooms)] += 1
        self.depth += m.shortest
        for room in m.rooms.values():
            self.types["Hall" if room.hall else room.rules.kind] += 1
            if not room.hall:
                self.combat += 1
                self.budget += room.budget
                self.scale += room.rules.scale
                self.coins += expected_coins(room)


class Lab:
    def __init__(self):
        self.number = self.level = self.difficulty = 1
        self.job = self.page = self.ascension = 0
        self.build = rogue.Build(None)
        self.shop = False
        self.buttons = []
        self.roll()

    def select(self, room):
        self.running = False
        self.batch = None
        self.selected = room
        self.roster = breakdown(room)
        self.detail = 0

    def simulate(self):
        if not self.running:
            self.batch = Batch()
            self.selected = None
        self.running = not self.running

    def roll(self):
        self.selected = self.batch = None
        self.running = False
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
            pg.draw.rect(screen, PANEL, (18, 68, 640, 570), border_radius=12)
            rect = self.image.get_rect(center=(338, 353))
            screen.blit(self.image, rect)
            scale = map_scale(self.map)
            for room in self.map.rooms.values():
                bounds = room.bounds
                hit = pg.Rect(rect.x+(bounds.left-self.map.left+1)*scale,
                              rect.y+(bounds.top+1)*scale, bounds.w*scale, bounds.h*scale)
                self.buttons.append((hit, lambda r=room: self.select(r), None))
                if room == self.selected:
                    pg.draw.rect(screen, GOLD, hit.inflate(3,3), 2, 4)
                elif hit.collidepoint(pg.mouse.get_pos()):
                    pg.draw.rect(screen, MINT, hit, 1, 4)
            button("Simulate 1 000 maps" if not self.running else "Stop simulation",
                   18, 654, 196, self.simulate, self.running)
            label(f"{len(self.map.rooms)} rooms    /    {self.map.shortest} before final    /    Click a room", 230, 663, MUTED, 20)
            pg.draw.rect(screen, PANEL, (674, 68, 388, 630), border_radius=12)
            x = 693
            if self.batch and self.batch.count:
                b = self.batch
                label(f"{encounters.grouped(b.count)} / 1 000 maps", x, 88, GOLD, 30)
                for i, line in enumerate((
                    f"Mean rooms   {b.rooms/b.count:.2f}     Route   {b.depth/b.count:.2f}",
                    f"Mean scale   {b.scale/b.combat:.2f}x    Threat   {encounters.grouped(b.budget/b.combat, 1)}",
                    f"Est. clear chest coins / map   {b.coins/b.count:.1f}",
                    "Full clears, before perks and rounding",
                )):
                    label(line, x, 128+i*25, MUTED, 20)
                label("ROOM DISTRIBUTION", x, 243, GOLD)
                for i, (kind, n) in enumerate(b.types.most_common()):
                    label(kind, x, 274+i*21, TEXT, 19)
                    pg.draw.rect(screen, MINT, (x+126, 276+i*21, max(1, int(145*n/b.rooms)), 10))
                    label(f"{100*n/b.rooms:.1f}%", x+285, 274+i*21, MINT, 19)
                label("MAP SIZE    /    FREQUENCY", x, 580, GOLD, 20)
                for i in range(9):
                    label(f"{i+12}   {b.sizes[i+12]}", x+(i%3)*115, 607+i//3*23, MUTED, 19)
                return
            room = self.selected
            if room is None:
                label("Dungeon overview", x, 94, GOLD, 30)
                for i, (title, color) in enumerate((("Doors", GOLD), ("Start", MINT),
                    ("Final room", "#ff8585"), ("Hall", "#8bc4ff"),
                    ("Crates", "#dfae79"), ("Secrets", "#d5a5ff"))):
                    label(title, x, 146+i*32, color)
                for i, secret in enumerate(self.map.vaults):
                    label(f"Room {secret.room}   /   {secret.kind}", x, 348+i*26, MUTED)
                label("Click a room to inspect its enemies,", x, 498)
                label("modifiers and chest rewards.", x, 525)
                return
            rules = room.rules
            label(f"Room {room.number}    /    {rules.danger}", x, 88, GOLD, 30)
            label(f"Depth {rules.depth}    Branch +{rules.branch}    {room.profile}", x, 126, MUTED)
            label(f"{room.layout}   /   {room.style}", x, 154, TEXT, 20)
            if room.hall:
                label("Shrine hall   /   Optional encounter", x, 194, MINT)
                return
            label(f"{rules.kind}    {rules.scale:.2f}x    Threat {encounters.grouped(room.budget)}", x, 183, MINT, 22)
            for i, mod in enumerate(rules.mods):
                label(mod, x+i*114, 213, GOLD, 17)
            secret = next((v for v in self.map.vaults if v.room == room.number), None)
            label("Secret   /   " + (secret.kind if secret else "None"), x, 241, MUTED)
            n, l, r = rules.odds
            label(f"Normal {n}%   Lapiz {l}%   Ruby {r}%", x, 275, GOLD, 21)
            label(f"Est. {expected_coins(room):.1f} coins   /   {rules.loot:g}x loot", x, 301, TEXT, 21)
            label("Clear chest before perks and rounding", x, 326, MUTED, 18)
            rows = list(self.roster.items())
            pages = max(1, (len(rows)+5)//6)
            label(f"ENEMIES    {self.detail+1}/{pages}", x, 375, GOLD)
            if pages > 1:
                button("Next", 964, 368, 74, lambda: setattr(self, "detail", (self.detail+1)%pages))
            for i, ((kind, rarity, hp, damage), count) in enumerate(rows[self.detail*6:][:6]):
                y = 410+i*46
                label(f"{count}x  {kind}  /  {rarity}", x, y, TEXT, 20)
                label(f"{encounters.grouped(hp, 2)} HP     Base damage {damage:.2f}", x, y+20, MUTED, 18)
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
            y = 180 + i*34
            label(name, 556, y)
            label(" + ".join(f"{v} {k}" for k, v in forge.price(b, name, cost).items()), 825, y, MINT, 20)
            label(desc, 556, y+16, MUTED, 18)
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
    return min(628 / (m.right - m.left + 2), 558 / (m.height + 2))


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
        if lab.running:
            lab.batch.sample(generate(lab.number, lab.difficulty))
            lab.running = lab.batch.count < 1000
        lab.draw(screen)
        pg.display.flip()
        event = pg.event.wait(1 if lab.running else 0)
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
