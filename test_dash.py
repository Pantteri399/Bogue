import unittest

import bogue
import forge
from test_rogue import start


class DashTests(unittest.TestCase):
    def test_classic_dash_is_personal_and_stops_at_crates(self):
        g = bogue.Game()
        g.seats = ["WASD", "Pad 1"]
        g.floor = set(range(10))
        g.crates = {3}
        p, other = g.players[:2]
        p.pos = 1
        g.dash_requests.add("WASD")
        g.move_player(0, 1, bogue.DASH_DURATION)
        self.assertTrue(2 <= p.pos < 2.2)
        self.assertEqual(p.dash_charges, 0)
        self.assertEqual(other.dash_charges, 1)
        g.move_player(0, 0, 4.99)
        self.assertEqual(p.dash_charges, 0)
        g.move_player(0, 0, 0.01)
        self.assertEqual(p.dash_charges, 1)

    def test_shop_ranks_and_round_refill(self):
        g = start()
        b = g.run.builds[0]
        b.job = "Scout"
        b.stage = "Shop"
        b.bag["Coin"] = 24
        for rank, distance in enumerate((2.5, 2.8), 1):
            for offer in forge.LOOT:
                if offer[0].startswith("Dash "):
                    b.offers = [offer]
                    self.assertTrue(b.buy(0))
            g.run.next_round()
            p = g.players[0]
            self.assertEqual(p.dash_charges, rank + 1)
            self.assertEqual(p.dash_cooldown, 5 - rank)
            self.assertEqual(p.dash_range, distance)
            p.dash_charges = 0
        self.assertEqual(b.bag["Coin"], 0)

    def test_diagonal_distance_and_serial_recharge(self):
        g = bogue.Game()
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
