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
        for number in range(1, 11):
            g.mode = "Shop"
            for player in (a, b):
                forge.begin(player, number)
                names = {o[0] for o in player.offers}
                self.assertEqual(len(names), 3)
                if "Resolve" in player.blessings:
                    self.assertNotIn("Resolve", names)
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
                if number in (5, 10):
                    self.assertEqual(player.stage, "Shop")
                    continue
                self.assertEqual(player.stage, "Confirm")
                self.assertFalse(player.buy(0))
            forge.shop_command(g, a, "done")
            self.assertEqual(g.mode, "Shop")
            forge.shop_command(g, b, "done")
            self.assertEqual(g.run.round, number + 1)
        self.assertIsNot(a.blessings, b.blessings)
        self.assertEqual(len(a.blessings), 10)
        self.assertEqual(a.job, "Demolitionist")

    def test_personal_income(self):
        g = start(2)
        a, b = g.run.builds
        a.blessings.append("Prosperity")
        g.run.foes.clear()
        for p in g.players:
            g.run.loot.extend([(p.pos, "Coin"), (p.pos, "Artifact")])
        for _ in range(55):
            g.tick(0.01, {})
        for item in ("Coin", "Artifact"):
            self.assertEqual((a.bag[item], b.bag[item]), (1.25, 1))
        a.credit_coins(10)
        self.assertEqual((a.bag["Coin"], b.bag["Coin"]), (13.75, 1))

    def test_personal_effects(self):
        g = start(2)
        a, b = g.run.builds
        a.blessings.extend(["Fleet", "Prosperity", "Haste"] * 2 + ["Resolve"])
        a.next_round()
        p, q = g.players
        self.assertAlmostEqual(p.speed, q.speed / 1.5)
        a.hurt(p)
        self.assertAlmostEqual(p.hp, 4.2)
        a.credit_loot("Blood", 1)
        self.assertEqual(a.bag["Blood"], 1.5)
        p.cool = 1
        forge.action(a, p, 0.5, False)
        self.assertAlmostEqual(p.cool, 0.2)
        g.drop(0)
        for _, due, _ in g.bombs.values():
            self.assertAlmostEqual(g.time - due, 2.1 / 1.6)

    def test_repeat_vigor(self):
        g = start(1)
        b = g.run
        for n in (1, 2):
            with patch("forge.random.sample", return_value=["Vigor", "Fleet", "Resolve"]):
                forge.begin(b, n)
            self.assertTrue(b.buy(0))
            b.next_round()
            self.assertEqual(g.players[0].hp, 5 + 3*n)
            self.assertEqual(b.maxhp, 5 + 3*n)

    def test_mastery(self):
        g = start(1)
        b, p = g.run, g.players[0]
        b.blessings.extend(["Mastery", "Mastery", "Might"])
        b.job = "Scout"
        p.dash_direction = 1
        forge.on_dash(b, p)
        self.assertEqual([s.delay for s in b.throws], [0, .15, .30])
        shot = b.throws[1]
        self.assertEqual(shot.damage, 2)
        shot.advance(b, .14)
        self.assertEqual(shot.pos, p.pos)
        with patch.object(b, "clear", return_value=True):
            shot.advance(b, .02)
        self.assertAlmostEqual(shot.pos, p.pos + .18)
        b.job = "Engineer"
        b.ranks["Twin rigs"] = 1
        for _ in range(5):
            p.cool = 0
            forge.action(b, p, .7, True)
        self.assertEqual(len(b.devices), 4)

    def test_shop_persistence_and_independence(self):
        g = start(2)
        a, b = g.run.builds
        for player in (a, b):
            player.job = "Demolitionist"
            forge.begin(player, 15)
        original = b.offers.copy()
        self.assertFalse(a.buy(0))
        a.bag.update(Point=55, Coin=50, Bone=20, Blood=10)
        for rank in range(5):
            forge.begin(a, 15+rank)
            loot = a.offers[-3:]
            for name in ("Blast size", "Capacity"):
                self.assertEqual(a.offers[0][0], name)
                self.assertTrue(a.buy(0))
                self.assertEqual(a.ranks[name], rank + 1)
                self.assertNotIn(name, [o[0] for o in a.offers])
            self.assertEqual(a.offers[-3:], loot)
        self.assertEqual(a.bag["Point"], 0)
        self.assertFalse(a.buy(0))
        forge.begin(a, 20)
        self.assertEqual(a.offers[:len(forge.CORE)-2], forge.CORE[2:])
        self.assertEqual(len(a.offers), len(forge.CORE)+3)
        a.bag.update(Artifact=10)
        self.assertTrue(a.buy(len(a.offers)-1))
        self.assertEqual(forge.price(a, "Speed", {"Point": 1}), {"Point": 12})
        self.assertEqual(b.offers, original)
        self.assertFalse(b.bag)
        self.assertEqual(b.ranks, {})

    def test_upgrade_prices(self):
        for name, _, _, cost in forge.BASE + sum(forge.EXTRA.values(), []):
            with self.subTest(name=name):
                self.assertGreater(cost["Coin"], 0)
                self.assertTrue(cost.get("Blood", 0) or cost.get("Bone", 0))
                self.assertEqual(cost.get("Artifact", 0), int(name in forge.RARE))
        b = start().run
        b.stage, b.job = "Shop", "Demolitionist"
        b.offers = [next(o for o in forge.EXTRA[b.job] if o[0] == "Aftershock")]
        b.bag.update(Coin=5, Bone=1)
        self.assertFalse(b.buy(0))
        self.assertEqual(b.bag["Coin"], 5)
        b.bag["Artifact"] = 1
        self.assertTrue(b.buy(0))
        self.assertEqual(sum(b.bag.values()), 0)

    def test_material_cost_compounds_per_item(self):
        b = start().run
        b.job = "Scout"
        b.ranks["Capacity"] = 2
        b.bag.update(Coin=16, Bone=5)
        offer = next(o for o in forge.LOOT if o[0] == "Quick fuse")
        for cost, bones in [(4, 1), (5, 2), (7, 2)]:
            forge.begin(b, 15)
            b.offers = [offer]
            self.assertEqual(forge.price(b, offer[0], offer[3]), {"Coin": cost, "Bone": bones})
            self.assertTrue(b.buy(0))
        self.assertEqual(b.bag["Coin"], 0)
        self.assertEqual(forge.price(b, "Speed", {"Point": 1}), {"Point": 6})

    def test_room_budget_in_header(self):
        import trials

        g = start()
        r = g.run
        room = next(x for x in r.map.rooms.values() if not x.hall and not x.rules.done)
        g.players[0].pos = next(iter(room.floor))
        room.budget = 1234
        self.assertEqual(trials.threat_label(r), f"Base threat {r.threat:,} (1 234)")
        room.rules.done = True
        self.assertEqual(trials.threat_label(r), f"Base threat {r.threat:,}")

    def test_refill_and_preview(self):
        g = start(2)
        b = g.run.builds[0]
        b.job = "Scout"
        forge.begin(b, 15)
        self.assertTrue(forge.PICKUP_UPGRADES.isdisjoint(o[0] for o in forge.available_stock(b)))
        b.bag.update(Point=1, Coin=100, Blood=100, Bone=100, Artifact=100)
        self.assertTrue(b.buy(next(i for i, o in enumerate(b.offers) if o[0] == "Shop refill")))
        b.choice = len(b.offers)-1
        with patch.object(forge.pg.time, "get_ticks", return_value=b.reveal_start):
            self.assertIsNotNone(forge.preview_item(b, b.offers[-1][0]))
            forge.shop_command(g, b, "buy")
            self.assertEqual(sum(b.ranks.values()), 1)
        for _ in range(3):
            self.assertTrue(b.buy(len(b.offers)-1))
        self.assertEqual(len(b.offers), len(forge.CORE)-1+2)
        before = b.bag.copy()
        for _ in range(2):
            name, _, _, cost = b.offers[-1]
            self.assertNotIn(name, forge.RARE | forge.PICKUP_UPGRADES)
            self.assertNotIn("Point", cost)
            self.assertTrue(b.buy(len(b.offers)-1))
        self.assertEqual(b.bag, before)
        self.assertEqual(len(b.offers), len(forge.CORE)-1)
        solo = start().run
        self.assertTrue(all(forge.eligible(solo, name) for name in forge.PICKUP_UPGRADES))

    def test_mouse_ready_and_reroll(self):
        g = start(4)
        b = g.run.builds[3]
        b.job = "Demolitionist"
        forge.begin(b, 15)
        pg = bogue.pg

        def click(y):
            forge.shop_event(
                g, pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=(960, 365 + y)), {}
            )

        click(95)
        self.assertEqual(b.stage, "Shop")
        b.refresh = True
        old = b.offers[-3:]
        click(330)
        self.assertNotEqual(b.offers[-3:], old)
        click(90 + len(b.offers) * forge.row_step(b))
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
