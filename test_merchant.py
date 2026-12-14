import unittest
from unittest.mock import patch

import pygame as pg

import bogue
import forge
import vault
from test_rogue import start


class MerchantTests(unittest.TestCase):
    def setUp(self):
        pg.font.init()
        self.g = start(2)
        self.r = self.g.run
        self.p, self.q = self.g.players
        with patch("vault.random.random", return_value=.3), patch("vault.random.choice", return_value="Merchant"):
            self.v = vault.Vault(self.r.map, self.r.map.enemy)
        self.r.map.vault = self.v
        self.v.breach(self.v.door)
        self.p.pos = self.v.center
        self.q.pos = self.v.door

    def test_group_shop(self):
        g, r, v = self.g, self.r, self.v
        dungeon, number = r.map, r.round
        v.tick(r.alive(), .01)
        self.assertEqual(g.mode, "Playing")
        self.q.pos = v.center + 1
        v.tick(r.alive(), .01)
        self.assertEqual(g.mode, "Shop")
        bogue.draw(pg.Surface((1280, 720)), g, {})
        for p in g.players:
            b = p.build
            self.assertEqual(b.stage, "Shop")
            b.bag["Point"] = 1
            b.choice = 1
            forge.shop_command(g, b, "buy")
            self.assertEqual((b.bag["Point"], p.capacity), (0, 2))
            self.assertEqual(g.mode, "Shop")
            forge.shop_command(g, b, "done")
        self.assertEqual((g.mode, r.map, r.round), ("Playing", dungeon, number))
        v.tick(r.alive(), .01)
        self.assertEqual(g.mode, "Playing")
        forge.begin(r, 1)
        self.assertEqual(r.stage, "Blessing")

    def test_fallen_player_can_shop_without_blocking_entry(self):
        self.q.alive = False
        self.q.build.job = "Scout"
        self.v.tick(self.r.alive(), .01)
        self.assertEqual(self.g.mode, "Shop")
        self.assertTrue(self.q.build.offers)
        self.assertFalse(self.q.alive)
