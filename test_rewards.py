import unittest
from unittest.mock import patch

import vault
from test_rogue import start


class Rewards(unittest.TestCase):
    def test_altar_once_after_last_wave(self):
        g = start()
        r = g.run
        m = r.map
        room = m.rooms[1]
        z = complex(*room.bounds.center)
        self.assertNotIn(z, g.crates)
        m.rewards()
        self.assertIsNone(room.ritual_start)
        r.foes.clear()
        room.pending = [object()]
        m.rewards()
        self.assertIsNone(room.ritual_start)
        room.pending.clear()
        room.reserve = 1
        m.rewards()
        self.assertIsNone(room.ritual_start)
        room.reserve = 0
        m.rewards()
        r.elapsed += 1
        m.rewards()
        self.assertNotIn(z, m.chests)
        r.elapsed += .5
        with patch("random.random", return_value=.04):
            m.rewards()
        self.assertIn(z, m.lapiz)
        self.assertEqual(m.chests[z], 1)
        g.players[0].pos = z
        m.process(g.players)
        self.assertNotIn(z, m.lapiz)
        r.elapsed += 5
        m.rewards()
        self.assertNotIn(z, m.chests)

    def test_shares(self):
        for tier, coins in [({}, 5), ({"lapiz": True}, 12), ({"ruby": True}, 20)]:
            g = start(4)
            r = g.run
            p = g.players[2]
            g.players[3].alive = False
            with patch("random.randrange", return_value=0), patch(
                "random.randint", side_effect=lambda lo, hi: lo
            ):
                vault.toss(r, p.pos, **tier)
            self.assertEqual(p.build.bag["Coin"], coins)
            self.assertEqual(p.build.bag["Artifact"], 1)
            if "ruby" in tier:
                self.assertTrue(p.build.ranks)
            for b in r.builds:
                if b is not p.build:
                    self.assertFalse(b.ranks)
                    for key in ("Coin", "Artifact", "Blood", "Bone"):
                        self.assertEqual(b.bag[key], p.build.bag[key]/4)
