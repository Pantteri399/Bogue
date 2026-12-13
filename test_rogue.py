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
        for y in GATES:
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
        self.assertEqual(g.run.bag["Coin"], 1)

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
        self.assertFalse(r.buy(3))
        self.assertTrue(r.buy(0))
        r.next_round()
        self.assertEqual(g.players[0].radius, 1.25)
        self.assertIn(11.25 + 18j, g.reach(10 + 18j, 1.25))
        r.bag.update(Point=100, Coin=100, Bone=10, Blood=10)
        for i, (name, _, cap, _) in enumerate(r.offers):
            while r.ranks[name] < cap:
                self.assertTrue(r.buy(i))
            before = r.bag.copy()
            self.assertFalse(r.buy(i))
            self.assertEqual(before, r.bag)
        r.next_round()
        p = g.players[0]
        self.assertEqual((p.radius, p.capacity), (3, 5))
        g.fire[p.pos] = 0.38
        g.tick(0.01, {})
        self.assertEqual(p.hp, 5)
        r.hurt(p)
        self.assertEqual(p.hp, 4)
        g.crates.add(p.pos + 1)
        self.assertIn(p.pos + 2, g.reach(p.pos, 3))
        g = bogue.Game()
        g.job = 1
        g.rogue = True
        g.action("keyboard")
        g.start()
        g.run.bag.update(Coin=6, Blood=1)
        self.assertTrue(g.run.buy(4))
        self.assertIn(11 + 17j, g.reach(10 + 18j, 1))

    def test_steering(self):
        for kind in HP:
            g = start()
            g.crates.clear()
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
