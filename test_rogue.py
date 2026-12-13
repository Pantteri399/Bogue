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
            self.assertEqual(set(HP), {e.kind for e in g.run.foes})
        g = start(2)
        g.players[0].pos = 10 + 25j
        g.players[1].pos = 10 + 29j
        g.tick(0.01, {})
        self.assertEqual(g.run.top, 20)
        g.players[0].pos = 10 + 1j
        g.players[1].pos = 11 + 1j
        g.tick(0.01, {})
        self.assertEqual(g.result, "Summit reached!")
        g.start()
        self.assertEqual(len(g.players), 2)
        self.assertEqual(g.run.progress, 0)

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
        self.assertEqual(g.result, "Summit reached!")
        self.assertEqual(g.run.bag["Coin"], 5)

    def test_bones(self):
        g = start()
        g.run.foes = []
        z = 10 + 55j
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
            e = Enemy(kind, 10 + 55j)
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
