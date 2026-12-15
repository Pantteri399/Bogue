import unittest

import bogue
import forge
from test_rogue import start


class DashTests(unittest.TestCase):
    def test_classic_ignores_dash(self):
        g = bogue.Game()
        g.seats = ["WASD"]
        g.dash_requests.add("WASD")
        p = g.players[0]
        origin = p.pos
        g.move_player(0, 0, 0.06)
        self.assertEqual(p.pos, origin)
        self.assertEqual(p.dash_charges, 1)

    def test_rogue_dash_is_personal_and_stops_at_crates(self):
        g = start(2)
        g.seats = ["WASD", "Pad 1"]
        g.floor = set(range(10))
        g.crates = {3}
        p, other = g.players[:2]
        p.pos, other.pos = 1, 5
        g.dash_requests.add("WASD")
        g.move_player(0, 1, bogue.DASH_DURATION)
        self.assertTrue(2 <= p.pos < 2.2)
        self.assertEqual(p.dash_charges, 0)
        self.assertEqual(other.dash_charges, 1)
        g.move_player(0, 0, 2.99)
        self.assertEqual(p.dash_charges, 0)
        g.move_player(0, 0, 0.01)
        self.assertEqual(p.dash_charges, 1)

    def test_shop_ranks_and_round_refill(self):
        g = start()
        b = g.run.builds[0]
        b.job = "Scout"
        b.stage = "Shop"
        b.bag.update(Coin=27, Bone=9)
        for rank, distance in enumerate((2.5, 2.8), 1):
            for offer in forge.EXTRA["Scout"]:
                if offer[0].startswith("Dash "):
                    b.offers = [offer]
                    self.assertTrue(b.buy(0))
            g.run.next_round()
            p = g.players[0]
            self.assertEqual(p.dash_charges, rank + 3)
            self.assertEqual(p.dash_cooldown, 3 - rank)
            self.assertEqual(p.dash_range, distance)
            p.dash_charges = 0
        self.assertEqual(b.bag["Coin"], 0)

    def test_diagonal_distance_and_serial_recharge(self):
        g = start()
        g.seats = ["Pad 1"]
        g.floor = {x + y * 1j for x in range(10) for y in range(10)}
        g.crates.clear()
        p = g.players[0]
        p.pos = 0
        p.dash_charges = p.dash_max = 3
        p.dash_cooldown = 3
        for _ in range(3):
            g.dash_requests.add("Pad 1")
            g.move_player(0, 1 + 1j, 0.06)
            g.move_player(0, 0, 0.12)
        self.assertAlmostEqual(abs(p.pos), 6)
        self.assertEqual(p.dash_charges, 0)
        g.move_player(0, 0, 2.64)
        self.assertEqual(p.dash_charges, 1)
        g.move_player(0, 0, 3)
        self.assertEqual(p.dash_charges, 2)

    def test_only_scout_can_buy_dash_upgrades(self):
        g = start()
        b = g.run.builds[0]
        b.stage = "Shop"
        b.bag["Coin"] = 20
        for job in forge.CLASSES:
            if job == "Scout":
                continue
            b.job = job
            for offer in forge.SCOUT_DASH:
                self.assertNotIn(offer, forge.LOOT + forge.EXTRA[job])
                b.offers = [offer]
                self.assertFalse(b.buy(0))
        self.assertEqual(b.bag["Coin"], 20)

    def test_only_scout_throws_once_per_dash(self):
        g = start(2)
        p, q = g.players
        p.build.job = "Scout"
        q.build.job = "Knight"
        g.dash_requests.update(g.seats)
        g.move_player(0, 1, 0.03)
        g.move_player(1, 1, 0.03)
        g.dash_requests.add(g.seats[0])
        g.move_player(0, -1, 0.03)
        self.assertEqual(q.dash_charges, 0)
        stone, = g.run.throws
        self.assertFalse(stone.javelin)
        self.assertEqual((stone.direction, stone.damage), (1, 1))
        g.run.next_round()
        self.assertFalse(g.run.throws)

    def test_javelin_hits_first_foe_and_respects_cover(self):
        from rogue import Enemy

        g = start()
        r = g.run
        p = g.players[0]
        p.build.job = "Scout"
        p.build.holy = True
        origin = p.pos
        g.floor.update(origin + i for i in range(5))
        g.crates.clear()
        first = Enemy("Skeleton", origin + 2)
        second = Enemy("Skeleton", origin + 3)
        r.foes = [second, first]
        g.dash_requests.add(g.seats[0])
        g.move_player(0, 1, 0.03)
        shot, = r.throws
        self.assertTrue(shot.javelin)
        forge.devices(r, 0.25)
        self.assertEqual(first.hp, first.maxhp - 2 - forge.bonus(r, p.build))
        self.assertEqual(second.hp, second.maxhp)
        self.assertFalse(r.throws)
        g.crates.add(origin + 1)
        blocked = forge.ScoutThrow(origin, 1, True, 5)
        self.assertFalse(blocked.advance(r, 0.25))
        self.assertEqual(second.hp, second.maxhp)

    def test_haste_recharges_dash(self):
        g = start()
        p = g.players[0]
        p.build.job = "Scout"
        p.build.blessings = ["Haste", "Haste"]
        p.build.ranks["Dash cooldown"] = 1
        p.build.apply(p)
        self.assertAlmostEqual(p.dash_cooldown, 1.25)
        p.dash_charges = 0
        p.dash_recovery = p.dash_cooldown
        g.move_player(0, 0, 1.24)
        self.assertEqual(p.dash_charges, 0)
        g.move_player(0, 0, .01)
        self.assertEqual(p.dash_charges, 1)
