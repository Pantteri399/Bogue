import random
import forge
import unittest
from unittest.mock import patch
import bogue
from rogue import Enemy, HP
import chambers


def start(n=1):
    g = bogue.Game()
    g.rogue = True
    for i in range(n):
        g.action(str(i))
    g.start()
    return g


class AscentTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(random.setstate, random.getstate())
        random.seed(514)

    def finish_combat(self, r):
        """Skip every wave in tests focused on party and shop transitions."""
        r.foes.clear()
        for room in r.map.rooms.values():
            room.pending.clear()
            room.reserve = 0
            room.rules.extra.clear()
            room.rules.waves.clear()
            room.rules.done = True
            room.rules.elapsed = 30

    def complete_choices(self, g):
        self.assertEqual(g.mode, "Shop")
        for b in g.run.builds:
            if g.run.round <= 10:
                self.assertEqual(b.stage, "Blessing")
                self.assertEqual(len(b.offers), 3)
                forge.shop_command(g, b, "buy")
                self.assertEqual(len(b.blessings), g.run.round)
            if g.run.round == 2:
                self.assertEqual(b.stage, "Class")
                forge.shop_command(g, b, "buy")
                self.assertTrue(b.job)
                self.assertEqual(b.stage, "Confirm")
            if g.run.round == 5:
                self.assertEqual(b.stage, "Shop")
                self.assertTrue(b.job)
            forge.shop_command(g, b, "done")
        self.assertEqual(g.mode, "Playing")

    def test_starting_threat(self):
        for level, budget in enumerate((1, 3, 5)):
            g = bogue.Game()
            g.level = level
            g.rogue = True
            g.action("0")
            g.start()
            self.assertEqual(g.run.map.rooms[1].budget, budget)
            self.assertEqual(g.run.round, 1)

    def test_guide_rounds_and_pause(self):
        rows = bogue.GUIDE["Foes 1"] + bogue.GUIDE["Foes 2"]
        rounds = {row[0]: row[2] for row in rows}
        self.assertEqual(rounds["Skeleton"], "2 / 2 / 1 / 1")
        self.assertEqual(rounds["Spider"], "2 / 2 / 1 / 1")
        g = start()
        g.mode = "Upgrades"
        g.guide_return = "Paused"
        g.page = 0
        pg = bogue.pg
        bogue.guide_input(g, pg.event.Event(pg.KEYDOWN, key=pg.K_DOWN))
        self.assertEqual(bogue.TABS[g.page].x, bogue.TABS[0].x)
        self.assertGreater(bogue.TABS[g.page].y, bogue.TABS[0].y)
        bogue.guide_input(g, pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE))
        self.assertEqual(g.mode, "Paused")

    def test_upgrade_guide(self):
        pg = bogue.pg
        g = bogue.Game()
        g.mode = "Upgrades"
        g.page = 0
        names = [row[0] for page in bogue.GUIDE.values() for row in page]
        expected = [o[0] for o in forge.BASE] + [
            o[0] for rows in forge.EXTRA.values() for o in rows
        ]
        for name in (
            expected
            + list(forge.CLASSES)
            + list(bogue.encounters.BASE)
            + list(bogue.encounters.MODIFIERS)
            + [bogue.encounters.TITLES[k][0] for k in bogue.encounters.BOSSES]
        ):
            self.assertIn(name, names)
        for i, tab in enumerate(bogue.TABS):
            bogue.guide_input(
                g, pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=tab.center)
            )
            self.assertEqual(g.page, i)
        bogue.guide_input(g, pg.event.Event(pg.KEYDOWN, key=pg.K_RIGHT))
        self.assertEqual(g.page, 0)
        bogue.guide_input(g, pg.event.Event(pg.CONTROLLERBUTTONDOWN, button=10))
        self.assertEqual(g.page, 1)
        bogue.guide_input(g, pg.event.Event(pg.CONTROLLERBUTTONDOWN, button=1))
        self.assertEqual(g.mode, "Menu")

    def test_personal_shop(self):
        g = start(4)
        g.seats = ["WASD", "Arrows", "Pad 1", "Pad 2"]
        r = g.run
        r.round = 5
        m = r.map
        for n in m.rooms:
            m.open_room(n)
        self.finish_combat(r)
        m.keys = 1
        for p in g.players:
            p.pos = m.exit.center + 1j
        m.process(g.players)
        self.assertEqual(g.mode, "Shop")
        for b in r.builds:
            self.assertEqual(b.stage, "Blessing")
            self.assertTrue(b.buy(0))
        self.assertTrue(all(len(b.offers) == len(forge.CLASSES) for b in r.builds))
        pg = bogue.pg
        forge.shop_event(g, pg.event.Event(pg.KEYDOWN, key=pg.K_RSHIFT), {})
        self.assertTrue(r.builds[1].job)
        self.assertIsNone(r.job)
        forge.shop_event(
            g,
            pg.event.Event(pg.CONTROLLERBUTTONDOWN, instance_id=2, button=0),
            {2: ("Pad 2", None)},
        )
        self.assertTrue(r.builds[3].job)
        self.assertIsNone(r.builds[2].job)
        r.builds[1].bag.update(Point=2, Coin=3, Bone=1)  # Includes the starting Blast guard rank.
        self.assertTrue(r.builds[1].buy(1))
        self.assertEqual(r.builds[1].ranks["Capacity"], 1)
        self.assertNotIn("Capacity", [o[0] for o in r.builds[1].offers])
        self.assertIn("Capacity", [o[0] for o in r.builds[3].offers])
        for b in r.builds:
            self.assertEqual(g.mode, "Shop")
            if not b.job:
                forge.shop_command(g, b, "done")
                self.assertFalse(b.ready)
                forge.shop_command(g, b, "buy")
            forge.shop_command(g, b, "done")
        self.assertEqual(g.mode, "Playing")
        self.assertEqual([p.capacity for p in g.players], [1, 2, 1, 1])

    def test_mimic(self):
        g = start(2)
        r = g.run
        with patch("vault.random.random", return_value=0.1):
            r.next_round()
        v = r.map.vault
        r.map.open_room(v.room)
        v.mimic = True
        r.foes = []
        r.map.chests.clear()
        g.crates.discard(v.door + 1)
        g.crates.discard(r.map.gate)
        p, q = g.players
        p.pos = v.door + 1
        g.drop(0)
        p.pos = q.pos = v.door + 3
        for _ in range(140):
            g.tick(0.02, {})
        self.assertEqual(v.state, "open")
        p.pos = v.center
        g.tick(0.02, {})
        self.assertNotIn(v.door, g.floor)
        self.assertTrue(all(p.pos in v.inside for p in g.players))
        for _ in range(58):
            g.tick(0.02, {})
        self.assertTrue(v.shots)
        v.boss.hp = 0
        g.tick(0.02, {})
        self.assertIn(v.door, g.floor)
        self.assertEqual(v.state, "ruby")
        q.pos = v.center
        before = [player.build.bag["Coin"] for player in (p, q)]
        g.tick(0.02, {})
        coins = q.build.bag["Coin"] - before[1]
        self.assertIn(coins, range(40, 51, 2))
        self.assertEqual(p.build.bag["Coin"] - before[0], coins / 4)
        self.assertTrue(r.relics[-1][-1])

    def test_enemy_spacing(self):
        g = start()
        g.floor = {complex(i, 10) for i in range(20)}
        g.crates.clear()
        g.players[0].pos = 10 + 10j
        a, b = g.run.foes = [Enemy("Demon", 5 + 10j), Enemy("Demon", 5.61 + 10j)]
        for _ in range(30):
            g.run.update_enemy(a, 0.02)
        self.assertGreaterEqual(abs(a.pos - b.pos), 0.6)

    def test_party(self):
        for n in range(1, 5):
            g = start(n)
            self.assertEqual(len(g.players), n)
            g.run.round = 4
            g.run.next_round()
            self.assertTrue(all(e.kind in HP for e in g.run.foes))
        g = start(2)
        r = g.run
        y = r.map.height - 9
        g.players[0].pos = complex(10, y)
        g.players[1].pos = complex(10, y + 2)
        g.tick(0.01, {})
        self.assertEqual(r.top, y - 6)
        for k in r.map.rooms:
            r.map.open_room(k)
        self.finish_combat(r)
        r.map.keys = 1
        g.players[0].pos = r.map.exit.tiles[1] + 1j
        g.players[1].pos = r.map.exit.tiles[1] + 6j
        g.tick(0.01, {})
        self.assertEqual(r.round, 1)
        g.players[1].pos = r.map.exit.tiles[2] + 1j
        g.tick(0.01, {})
        self.assertEqual(len(g.players), 2)
        self.complete_choices(g)
        self.assertEqual(r.round, 2)

    def test_climb(self):
        with patch("random.choices", return_value=[1]):
            g = start()
        r = g.run
        r.foes.clear()
        p = g.players[0]
        for y in (24, 23, 12, 11):
            for _ in range(500):
                if p.pos.imag <= y + 1.05:
                    break
                g.tick(0.02, {"0": -1j})
            g.drop(0)
            for i in range(130):
                g.tick(0.02, {"0": 1j if i < 28 else 0})
            self.assertNotIn(complex(10, y), g.crates)
        for _ in range(350):
            g.tick(0.02, {"0": -1j})
        self.assertEqual(r.round, 1)
        self.assertGreaterEqual(r.bag["Coin"], 4)
        r.map.keys = 1
        g.tick(0.01, {})
        self.complete_choices(g)
        self.assertEqual(r.round, 2)

    def test_hallway_fork(self):
        for index in (0, -1):
            g = start()
            r = g.run
            r.foes = []
            import random

            pick = random.choice

            def choose(seq):
                return seq[index] if isinstance(seq[0], chambers.Door) else pick(seq)

            with (
                patch("random.random", return_value=0.6),
                patch("random.choice", side_effect=choose),
            ):
                m = r.map = chambers.Chambers(r, Enemy, 4, True, start_hall=True)
            self.assertTrue(m.rooms[1].hall)
            door = m.doors[:2][index]
            self.assertEqual(m.order, [1, door.targets[0]])
            self.assertTrue(set(door.tiles) <= g.floor)
            for door in [
                next(d for d in m.doors if d.side),
                next(d for d in m.doors if d.targets == (m.last,)),
                m.exit,
            ]:
                key = next(e for e in r.foes if getattr(e, "key", False))
                key.hp = 0
                p = g.players[0]
                p.pos = key.pos
                g.tick(0.01, {})
                p.pos = door.center + (
                    1j if not door.side else (-1 if index == 0 else 1)
                )
                m.process([p])
            self.complete_choices(g)
            self.assertEqual(r.round, 2)

    def test_branch(self):
        for choice in (0, 1):
            g = start()
            r = g.run
            r.foes = []
            m = r.map = chambers.Chambers(r, Enemy, 4, True, start_hall=False)
            first = m.doors[choice]
            side = next(d for d in m.doors if d.side)
            upper = next(d for d in m.doors if d.targets == (m.last,))
            self.assertFalse(any(z in g.floor for z in first.tiles))
            p = g.players[0]
            p.pos = first.center + 1j
            m.process([p])
            self.assertEqual(m.order, [1])
            for door in (first, side, upper, m.exit):
                key = next(e for e in r.foes if getattr(e, "key", False))
                r.foes = [key]
                key.hp = 0
                p.pos = key.pos
                g.tick(0.01, {})
                self.assertEqual(m.keys, 1)
                if door == side:
                    self.assertFalse(m.ready(upper))
                p.pos = door.center + (
                    1j if not door.side else (-1 if choice == 0 else 1)
                )
                m.process([p])
                self.assertEqual(m.keys, 0)
            self.assertEqual(m.order[1], first.targets[0])
            self.assertEqual(len(m.order), 4)
            self.complete_choices(g)
            self.assertEqual(r.round, 2)

    def test_chests(self):
        g = start()
        m = g.run.map
        m.chests = {g.players[0].pos: 1}
        for _ in range(2):
            m.process(g.players)
        self.assertEqual(len(g.run.relics), 1)
        self.assertGreaterEqual(g.run.bag["Coin"], 5)
        self.assertEqual(len(m.chests), 0)

    def test_bones(self):
        g = start()
        g.run.foes = []
        z = g.players[0].pos - 1j
        g.crates.add(z)
        for _ in range(2):
            g.run.shots = [(z - 0.6j, 5j, 1, 1, None)]
            g.tick(0.05, {})
            if not g.run.loot:
                self.assertIn(z, g.run.cracked)
        self.assertNotIn(z, g.crates)
        self.assertIn((z, "Coin"), g.run.loot)

    def test_giant(self):
        g = start(3)
        g.run.round = 4
        g.run.next_round()
        for num in g.run.map.rooms:
            g.run.map.open_room(num)
        e = next(e for e in g.run.foes if e.big)
        e.facing = 1
        for p, d in zip(g.players, [2, -1, 2.1]):
            p.pos = e.pos + d
        g.run.slam(e)
        self.assertEqual([p.hp for p in g.players], [3, 5, 5])
        g.run.top = 0
        self.assertTrue(g.run.summon(e))
        for demon in g.run.foes[-2:]:
            self.assertIs(demon.rally, e)
            self.assertTrue(g.run.fits(demon, demon.pos))
            d = abs(demon.pos - e.pos)
            for _ in range(60):
                g.run.update_enemy(demon, 0.02)
            self.assertLess(abs(demon.pos - e.pos), d)

    def test_loot(self):
        for kind, item in [
            ("Demon", "Blood"),
            ("Big Demon", "Blood"),
            ("Skeleton", "Bone"),
            ("Slime", "Artifact"),
        ]:
            g = start()
            e = Enemy(kind, 10 + 15j)
            e.hp = 1
            g.run.foes = [e]
            g.bombs[e.pos] = (0, g.time, 1)
            with patch("random.random", return_value=0.001):
                g.tick(0.01, {})
            self.assertIn((e.pos, item), g.run.loot)

    def test_classic(self):
        g = bogue.Game()
        g.action("WASD")
        g.start()
        self.assertEqual(len(g.players), 4)
        g.fire[0] = 0.38
        g.tick(0.01, {})
        self.assertEqual(g.result, "Bots win!")

    def test_rounds(self):
        g = start()
        r = g.run
        for n in range(1, 11):
            self.assertEqual(r.round, n)
            for num in r.map.rooms:
                r.map.open_room(num)
            self.finish_combat(r)
            g.players[0].pos = r.map.exit.tiles[1] + 1j
            g.tick(0.01, {})
            self.assertEqual(g.mode, "Playing")
            r.map.keys = 1
            g.tick(0.01, {})
            if n <= 10 or n % 5 == 0:
                self.complete_choices(g)
            else:
                self.assertEqual(g.mode, "Playing")
            self.assertEqual(r.round, n + 1)

    def test_shop(self):
        g = start()
        r = g.run
        r.gain(Enemy("Big Demon", 0))
        self.assertEqual((r.level, r.bag["Point"]), (3, 2))
        self.assertIsNone(r.job)
        r.round = 2
        forge.begin(r, 2)
        r.buy(0)
        r.buy(0)
        r.round = 5
        forge.begin(r, 5)
        self.assertTrue(r.buy(0))
        self.assertEqual(r.stage, "Shop")
        self.assertEqual(r.job, "Demolitionist")
        r.bag.update(Point=250, Coin=500, Blood=100, Bone=100, Artifact=10)
        n = len(forge.CORE)
        self.assertEqual(r.offers[:n], forge.CORE)
        self.assertEqual(len(r.offers), n + 3)
        first, *others = r.offers[n:]
        self.assertTrue(r.buy(n))
        self.assertNotIn(first, r.offers)
        self.assertEqual(others, r.offers[n:])
        for visit in range(5):
            if visit:
                forge.begin(r, 10 + visit)
            for name, _, cap, _ in forge.CORE:
                if r.ranks[name] < cap:
                    self.assertTrue(r.buy(0))
                self.assertNotIn(name, [item[0] for item in r.offers])
                self.assertEqual(r.ranks[name], min(visit+1, cap))
        r.next_round()
        p = g.players[0]
        self.assertEqual((p.radius, p.capacity), (2.75, 6))
        hp = p.hp
        g.fire[p.pos] = 0.38
        g.tick(0.01, {})
        self.assertEqual(p.hp, hp)
        r.hurt(p)
        self.assertAlmostEqual(p.hp, hp - (0.8 if "Resolve" in r.blessings else 1))

    def test_classes(self):
        self.assertEqual(len(forge.CLASSES), 6)
        for i, job in enumerate(forge.CLASSES):
            g = start()
            r = g.run
            forge.begin(r, 2)
            r.buy(0)
            r.buy(i)
            self.assertEqual(r.job, job)
            r.next_round()
            p = g.players[0]
            r.foes = [Enemy("Demon", p.pos + 1)]
            forge.action(r, p, 0.7, True)
            self.assertGreater(p.cool, 0)
            if job == "Engineer":
                self.assertEqual(len(r.devices), 1)
            elif job == "Warden":
                self.assertEqual(p.guard, 3)
            elif job == "Alchemist":
                self.assertEqual(r.antidotes, [(.5, 4)])
            elif job == "Scout":
                self.assertEqual(p.sprint, 3)
            else:
                self.assertLessEqual(r.foes[0].hp, 0)

    def test_quake(self):
        g = start()
        r = g.run
        p = g.players[0]
        p.pos = r.map.exit.center + 8j
        for num in r.map.rooms:
            r.map.open_room(num)
        r.map.rooms[r.map.last].reserve = 2
        e = Enemy("Big Demon", r.map.exit.center - 1 + 4.5j, room=r.map.last, boss=True)
        r.foes = [e]
        g.tick(0.02, {})
        self.assertTrue(e.ranged and e.windup)
        for _ in range(70):
            g.tick(0.02, {})
        self.assertLess(p.hp, 5)
        e.roar = 0
        g.tick(0.02, {})
        self.assertGreater(e.cry, 0)
        self.assertGreater(r.shake, 0)

    def test_steering(self):
        for kind in HP:
            g = start()
            g.crates.clear()
            g.floor = {complex(x, y) for x in range(21) for y in range(27)}
            g.players[0].pos = 14 + 18j
            e = Enemy(kind, 9 + 16j)
            g.bombs[10 + 16j] = (0, 0, 1)
            self.assertTrue(g.run.fits(e, 10 + 16j))
            goal = g.run.route(e, g.players[0].pos)
            self.assertEqual(goal, g.players[0].pos)
            if kind not in (
                "Mimic",
                "Mimicling",
                "Thamiel",
                "Dungeon Heart",
                "The Forgotten Knight",
                "Slime King",
                "Bone Emperor",
                "The Abyss Lord",
            ):
                e.cooldown = 2
                g.run.update_enemy(e, 0.02)
                self.assertGreater(e.pos.real, 9)
                self.assertGreater(e.pos.imag, 16)

    def test_room_connectivity(self):
        g = start()
        r = g.run
        for n in range(1, 5):
            for split in (False, True):
                r.foes = []
                m = chambers.Chambers(r, Enemy, n, split, start_hall=False)
                self.assertEqual(len(m.rooms), n)
                self.assertTrue(m.rooms[1].floor <= g.floor)
                self.assertIn(m.gate, g.crates)
                self.assertTrue(all(2 <= len(d.tiles) <= 4 for d in m.doors))
                for room in m.rooms.values():
                    self.assertEqual(
                        sum(bool(getattr(e, "key", False)) for e in room.guards),
                        int(not room.hall),
                    )
                    for e in room.guards:
                        self.assertIn(e.pos, room.floor - room.boxes)
                    m.open_room(room.number)
                queue = [next(iter(g.floor))]
                seen = set(queue)
                for z in queue:
                    for d in (1, -1, 1j, -1j):
                        if z + d in g.floor and z + d not in seen:
                            seen.add(z + d)
                            queue.append(z + d)
                self.assertEqual(seen, g.floor)
                self.assertTrue(set(m.chests) <= seen - g.crates)
