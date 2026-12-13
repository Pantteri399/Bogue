"""Seeded integration checks for personal rewards, purchasing and spawning."""

import random
import unittest
from unittest.mock import patch

import bogue
import forge
from rogue import Enemy
from test_rogue import start


class ProgressionTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(random.setstate, random.getstate())
        random.seed(329)

    def test_blessings_and_ready(self):
        g = start(2)
        a, b = g.run.builds
        for number in range(1, 5):
            g.mode = "Shop"
            for player in (a, b):
                forge.begin(player, number)
                names = {o[0] for o in player.offers}
                self.assertEqual(len(names), 3)
                self.assertTrue(names.isdisjoint(player.blessings))
                forge.shop_command(g, player, "done")
                self.assertFalse(player.ready)
                forge.shop_command(g, player, "reroll")
                self.assertEqual(names, {o[0] for o in player.offers})
                selected = player.offers[1][0]
                self.assertTrue(player.buy(1))
                self.assertIn(selected, player.blessings)
                if number == 2:
                    self.assertEqual(player.stage, "Class")
                    self.assertTrue(player.buy(0))
                self.assertEqual(player.stage, "Confirm")
                self.assertFalse(player.buy(0))
            forge.shop_command(g, a, "done")
            self.assertEqual(g.mode, "Shop")
            forge.shop_command(g, b, "done")
            self.assertEqual(g.run.round, number + 1)
        self.assertIsNot(a.blessings, b.blessings)
        self.assertEqual(len(a.blessings), 4)
        self.assertEqual(a.job, "Demolitionist")

    def test_personal_income(self):
        g = start(2)
        a, b = g.run.builds
        a.blessings.add("Prosperity")
        g.run.foes.clear()
        for p in g.players:
            g.run.loot.extend([(p.pos, "Coin"), (p.pos, "Artifact")])
        g.tick(0.01, {})
        self.assertEqual((a.bag["Coin"], b.bag["Coin"]), (7.5, 6))
        a.ranks["Scavenger"] = 1
        g.run.loot.append((g.players[0].pos, "Coin"))
        g.tick(0.01, {})
        self.assertEqual(a.bag["Coin"], 10)
        v = g.run.map.vault
        v.kind = "Vault"
        v.state, v.mimic, v.center = "open", False, g.players[0].pos
        v.tick(g.players, 0.01)
        self.assertEqual((a.bag["Coin"], b.bag["Coin"]), (22.5, 6))

    def test_personal_effects(self):
        g = start(2)
        a, b = g.run.builds
        a.blessings.update(forge.BLESSINGS)
        g.players[0].hp = 2
        a.next_round()
        p, q = g.players
        self.assertEqual((p.hp, a.maxhp, p.radius), (3.5, 5.5, 1.125))
        self.assertLess(p.speed, q.speed)
        a.hurt(p)
        self.assertAlmostEqual(p.hp, 2.55)
        a.gain(Enemy("Demon", 0))
        self.assertEqual((a.xp, b.xp), (11, 10))
        a.foes.clear()
        a.loot.append((p.pos + 1, "Blood"))
        with patch("random.random", return_value=0.01):
            g.tick(0.01, {})
        self.assertEqual(a.bag["Blood"], 2)
        p.cool = 1
        forge.action(a, p, 0.5, False)
        self.assertAlmostEqual(p.cool, 0.45)
        for _ in range(3):
            g.drop(0)
            p.pos -= 1j
        self.assertEqual(len(g.bombs), 2)
        for _, due, _ in g.bombs.values():
            self.assertAlmostEqual(g.time - due, 2)
        self.assertFalse(p.reserve)
        self.assertFalse(q.reserve)

    def test_shop_persistence_and_independence(self):
        g = start(2)
        a, b = g.run.builds
        for player in (a, b):
            player.job = "Demolitionist"
            forge.begin(player, 5)
        original = b.offers.copy()
        self.assertFalse(a.buy(0))
        a.bag.update(Point=3, Coin=20, Bone=10, Blood=10)
        loot = a.offers[3:]
        for name in ("Blast size", "Capacity", "Speed"):
            self.assertEqual(a.offers[0][0], name)
            self.assertTrue(a.buy(0))
            self.assertNotIn(name, [o[0] for o in a.offers])
            self.assertEqual(a.offers[-3:], loot)
        self.assertEqual(a.bag["Point"], 0)
        for number in (10, 15):
            forge.begin(a, number)
            old = a.offers.copy()
            forge.shop_command(g, a, "reroll")
            self.assertEqual(len(a.offers), 3)
            self.assertFalse(any(o in old for o in a.offers))
            self.assertTrue(all("Point" not in o[3] for o in a.offers))
            bag = a.bag.copy()
            bag.subtract(a.offers[0][3])
            self.assertTrue(a.buy(0))
            self.assertEqual(a.bag, bag)
        self.assertEqual(b.offers, original)
        self.assertFalse(b.bag)
        self.assertEqual(b.ranks, {})

    def test_mouse_ready_and_reroll(self):
        g = start(4)
        b = g.run.builds[3]
        b.job = "Demolitionist"
        forge.begin(b, 5)
        pg = bogue.pg

        def click(y):
            forge.shop_event(
                g, pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=(960, 365 + y)), {}
            )

        click(95)
        self.assertEqual(b.stage, "Shop")
        old = b.offers[3:]
        click(330)
        self.assertNotEqual(b.offers[3:], old)
        click(95 + 6 * 33)
        self.assertTrue(b.ready)

    def test_spawn_footprints_and_cap(self):
        g = start(4)
        r = g.run
        for number in (1, 5, 6, 10, 25, 30):
            for seed in range(10):
                random.seed(seed)
                r.round = number - 1
                r.next_round()
                for num in r.map.rooms:
                    r.map.open_room(num)
                for _ in range(3):
                    for i, e in enumerate(r.foes):
                        self.assertTrue(r.fits(e, e.pos))
                        for z in g.crates:
                            d = z - e.pos
                            self.assertGreaterEqual(
                                max(abs(d.real), abs(d.imag)), 0.5 + e.radius
                            )
                        self.assertTrue(
                            all(
                                abs(e.pos - f.pos) >= e.radius + f.radius
                                for f in r.foes[:i]
                            )
                        )
                    for num, room in r.map.rooms.items():
                        self.assertLessEqual(
                            sum(e.room == num for e in r.foes), room.cap
                        )
                    r.foes = r.foes[::2]
                    r.delta = 3
                    r.map.reinforce(g.players)
