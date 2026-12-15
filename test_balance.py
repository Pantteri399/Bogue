import random
import unittest
from unittest.mock import patch

import forge
import ritual
from rogue import Enemy
from test_rogue import start


class BalanceTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(random.setstate, random.getstate())
        random.seed(329)
        self.g = start(2)
        self.r = self.g.run
        self.p = self.g.players[0]

    def test_chain_hits_once_per_bomb_with_each_owners_damage(self):
        g = self.g
        z = self.p.pos
        g.floor.update((z, z + 1))
        g.crates.difference_update((z, z + 1))
        self.r.builds[1].ranks["Overcharge"] = 1
        e = Enemy("Demon", z + .5)
        e.hp = 10
        self.r.foes = [e]
        g.bombs = {z: (0, g.time, 1), z + 1: (1, g.time - 2, 1)}
        g.tick(.01, {})
        self.assertFalse(g.bombs)
        self.assertEqual(e.hp, 7)
        g.tick(.01, {})
        self.assertEqual(e.hp, 7)

    def test_level_growth(self):
        self.r.gain(Enemy("Big Demon", 0))
        self.assertEqual(self.r.level, 3)
        self.assertAlmostEqual(self.r.maxhp, 5 * 1.0103**2)
        self.assertAlmostEqual(self.p.hp, self.r.maxhp)
        e = Enemy("Big Demon", 0)
        hp = e.hp
        forge.bomb_hit(self.r, self.r, e, 0)
        self.assertAlmostEqual(hp - e.hp, 1.0103**2)

    def test_demolitionist_pickup(self):
        b = self.r
        b.stage, b.reward_round = "Class", 2
        forge.roll(b)
        self.assertTrue(b.buy(list(forge.CLASSES).index("Demolitionist")))
        self.assertEqual(b.ranks["Blast guard"], 1)
        b.ranks["Capacity"] = 2
        b.orbits.append((self.p.pos, ritual.CRUCIFIX, self.p, .5, 1))
        self.g.tick(.01, {})
        self.assertEqual(self.p.capacity, 6)
        self.assertEqual(b.damage_scale, 1.75)
        self.g.drop(0)
        self.assertAlmostEqual(self.g.time - self.g.bombs[self.p.pos][1], 2.52)

    def test_rarity_gate(self):
        for number in range(1, 6):
            self.r.round = number
            shrine = ritual.Shrine(self.r.map.rooms[1], 1)
            self.p.pos = shrine.center
            with patch("ritual.roll_rarity", return_value="Blue"), patch("ritual.summon"):
                shrine.tick(self.r, [self.p])
            self.assertEqual(shrine.demon.rarity, "Gray" if number < 5 else "Blue")
