import forge
import unittest
from unittest.mock import patch
import bogue
from rogue import Enemy, GATES, HP


def start(n=1):
    g = bogue.Game()
    g.rogue = True
    for i in range(n):
        g.action(str(i))
    g.start()
    return g


class AscentTests(unittest.TestCase):
    def test_party(self):
        for n in range(1, 5):
            g = start(n)
            self.assertEqual(len(g.players), n)
            g.run.round = 4
            g.run.next_round()
            self.assertEqual(set(HP), {e.kind for e in g.run.foes})
        g = start(2)
        g.players[0].pos = 10 + 8j
        g.players[1].pos = 10 + 10j
        g.tick(0.01, {})
        self.assertEqual(g.run.top, 2)
        g.players[0].pos = 10 + 1j
        g.players[1].pos = 11 + 1j
        g.tick(0.01, {})
        self.assertEqual(g.mode, "Clear")
        g.run.next_round()
        self.assertEqual(len(g.players), 2)
        self.assertEqual(g.run.round, 2)

    def test_climb(self):
        g = start()
        g.run.foes.clear()
        p = g.players[0]
        for y in [row for gate in GATES for row in (gate + 1, gate)]:
            for _ in range(300):
                if p.pos.imag <= y + 1.05:
                    break
                g.tick(0.02, {"0": -1j})
            g.drop(0)
            for i in range(130):
                g.tick(0.02, {"0": 1j if i < 28 else 0})
            self.assertNotIn(complex(10, y), g.crates)
        for i in range(300):
            g.tick(0.02, {"0": -1j})
        self.assertEqual(g.mode, "Clear")
        self.assertEqual(g.run.bag["Coin"], 4)

    def test_bones(self):
        g = start()
        g.run.foes = []
        z = 10 + 15j
        g.crates.add(z)
        for _ in range(2):
            g.run.shots = [(z - 0.6j, 5j, 1)]
            g.tick(0.05, {})
            if not g.run.loot:
                self.assertIn(z, g.run.cracked)
        self.assertNotIn(z, g.crates)
        self.assertIn((z, "Coin"), g.run.loot)

    def test_giant(self):
        g = start(3)
        g.run.round = 4
        g.run.next_round()
        e = g.run.foes[-1]
        e.facing = 1
        for p, d in zip(g.players, [2, -1, 2.1]):
            p.pos = e.pos + d
        g.run.slam(e)
        self.assertEqual([p.hp for p in g.players], [3, 5, 5])
        g.run.top = 0
        self.assertTrue(g.run.summon(e))
        for demon in g.run.foes[-2:]:
            self.assertIs(demon.rally, e)
            self.assertTrue(demon.pos.imag < 0 or demon.pos.imag > 15)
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
            g.fire[e.pos] = 0.38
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
            g.players[0].pos = 10 + 1j
            g.tick(0.01, {})
            if n % 5 == 0:
                self.assertEqual(g.mode, "Playing")
                r.foes.clear()
                g.tick(0.01, {})
                self.assertEqual(g.mode, "Shop")
            else:
                self.assertEqual(g.mode, "Clear")
            r.next_round()

    def test_shop(self):
        g = start()
        r = g.run
        r.gain(Enemy("Big Demon", 0))
        self.assertEqual((r.level, r.bag["Point"]), (3, 2))
        self.assertIsNone(r.job)
        forge.roll(r)
        self.assertEqual(len(r.offers), 2)
        r.buy(0)
        self.assertEqual(len(r.offers), 2)
        r.buy(0)
        self.assertIsNotNone(r.path)
        r.bag.update(Point=100, Coin=100, Blood=100, Bone=100)
        first, other = r.offers
        self.assertTrue(r.buy(0))
        self.assertNotEqual(first, r.offers[0])
        self.assertEqual(other, r.offers[1])
        for i in range(100):
            if not r.offers:
                break
            self.assertTrue(r.buy(0))
        self.assertEqual(r.offers, [])
        for name, _, cap, _ in forge.BASE:
            self.assertEqual(r.ranks[name], cap)
        r.next_round()
        p = g.players[0]
        self.assertEqual((p.radius, p.capacity), (3, 5))
        hp = p.hp
        g.fire[p.pos] = 0.38
        g.tick(0.01, {})
        self.assertEqual(p.hp, hp)
        r.hurt(p)
        self.assertEqual(p.hp, hp - 1)

    def test_paths(self):
        for job, paths in forge.PATHS.items():
            for i, (path, _) in enumerate(paths):
                g = start()
                r = g.run
                forge.roll(r)
                if job not in [o[0] for o in r.offers]:
                    forge.roll(r)
                r.buy([o[0] for o in r.offers].index(job))
                r.buy(i)
                self.assertEqual(r.path, path)
                r.next_round()
                p = g.players[0]
                r.buttons = {"0"}
                r.foes = []
                for _ in range(40 if job == "Engineer" else 0):
                    g.tick(0.02, {})
                if job == "Engineer":
                    self.assertEqual(len(r.devices), 1)
                    self.assertEqual(r.devices[0][-1], path == "Sapper")
                if job in ("Engineer", "Melee"):
                    r.foes = [Enemy("Demon", p.pos + 1)]
                    for _ in range(10):
                        g.tick(0.02, {})
                    self.assertFalse(r.foes, path)
                if path == "Pyromancer":
                    self.assertIn(p.pos + 1 + 1j, g.reach(p.pos, 1))
                if path == "Driller":
                    g.crates.add(p.pos + 1)
                    self.assertIn(p.pos + 2, g.reach(p.pos, 1))

    def test_quake(self):
        g = start()
        r = g.run
        p = g.players[0]
        p.pos = 10 + 8j
        e = Enemy("Big Demon", 9.5 + 4.5j)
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
            self.assertEqual(
                abs(goal - e.pos), 1
            ) if kind == "Slime" else self.assertEqual(goal, g.players[0].pos)
            if kind != "Slime":
                e.cooldown = 2
                g.run.update_enemy(e, 0.02)
                self.assertGreater(e.pos.real, 9)
                self.assertGreater(e.pos.imag, 16)
