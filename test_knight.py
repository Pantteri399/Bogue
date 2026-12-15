import unittest
from unittest.mock import patch

import forge
from rogue import Enemy
from test_rogue import start


class KnightTests(unittest.TestCase):
    def setUp(self):
        self.g = start(2)
        self.r = self.g.run
        self.p = self.g.players[0]
        self.r.job = "Knight"
        self.r.ranks.update(["Enrage", "Cleave", "Close guard", "Hold fast"])
        self.r.foes.clear()

    def swing(self):
        self.p.cool = 0
        with patch.object(self.g, "walk"), patch.object(self.r, "line", return_value=True):
            forge.action(self.r, self.p, 0, True)

    def test_combo(self):
        r, p = self.r, self.p
        p.hp = 3
        r.foes = [Enemy("Demon", p.pos + 1) for _ in range(6)]
        for e in r.foes:
            e.hp = 2
        self.swing()
        self.assertEqual(p.hp, 3.5)
        self.assertEqual(r.combo, 5)
        self.assertEqual(p.sword_scale, 1)
        self.assertEqual(self.r.builds[1].combo, 0)
        target = Enemy("Demon", p.pos + 2.9)
        target.hp = 20
        r.foes = [target]
        self.swing()
        self.assertEqual(p.sword_scale, 1.5)
        self.assertAlmostEqual(target.hp, 20 - 2 * 1.75)
        self.assertEqual(p.hp, 3.5)
        forge.action(r, p, 2, False)
        target.hp = 1
        forge.bomb_hit(r, r, target, p.pos)
        self.assertEqual(r.combo_time, 3)
        forge.action(r, p, 2, False)
        self.assertEqual(r.combo, 5)
        forge.action(r, p, 1, False)
        self.assertEqual(r.combo, 0)
        target.hp = 20
        self.swing()
        self.assertEqual(target.hp, 20)

    def test_guard(self):
        p = self.p
        self.r.hurt(p, 1, Enemy("Demon", p.pos + 2))
        self.assertAlmostEqual(p.hp, 4.3)
        p.immune = 0
        self.r.hurt(p, 1, Enemy("Demon", p.pos + 3))
        self.assertAlmostEqual(p.hp, 3.3)

    def test_mastery_limit(self):
        b = self.r
        b.blessings.extend(["Mastery", "Mastery"])
        forge.begin(b, 3)
        self.assertNotIn("Mastery", [o[0] for o in b.offers])
        b.offers = [("Mastery", "", 1, {})]
        self.assertFalse(b.buy(0))
        self.assertEqual(b.mastery, 2)
        self.assertTrue(forge.blessing_available(b.builds[1], "Mastery"))

    def test_mastery_swings(self):
        r, p = self.r, self.p
        r.ranks.clear()
        for stacks in range(3):
            r.blessings = ["Mastery"] * stacks
            r.foes = [Enemy("Demon", p.pos + d) for d in (1, 1+1j, -1.5)]
            for e in r.foes:
                e.hp = 10
            self.swing()
            self.assertEqual([e.hp for e in r.foes], [8, 8 if stacks else 10, 10])
            with patch.object(r, "line", return_value=True):
                forge.action(r, p, .21, False)
                self.assertEqual(r.foes[0].hp, 8)
                forge.action(r, p, .01, False)
            self.assertEqual(p.swing_direction, -1 if stacks == 2 else 1)
            self.assertEqual(r.foes[0].hp, 6 if stacks == 2 else 8)
            self.assertEqual(r.foes[2].hp, 10)
            forge.action(r, p, 1, False)
