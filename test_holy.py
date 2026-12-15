"""Threat thresholds and personal class bonuses from Thamiel."""

import random
import unittest
from unittest.mock import patch

import forge
import ritual
from rogue import Enemy
from test_rogue import start


class HolyTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(random.setstate, random.getstate())
        random.seed(72)
        self.g = start(2)
        self.r = self.g.run
        self.p, self.q = self.g.players
        self.g.floor = {complex(x, y) for x in range(21) for y in range(21)}
        self.g.crates.clear()
        self.p.pos = 10 + 10j
        self.q.pos = self.p.pos + 1j
        self.b = self.p.build
        self.b.holy = True
        self.target = Enemy("Big Demon", self.p.pos + 1, rarity="Blue")
        self.r.foes = [self.target]
        self.r.round = 8
        self.assertEqual(len(str(self.r.threat)), 3)

    def test_thresholds(self):
        for threat, base, upgrade in [
            (1, "Gray", "Red"),
            (100, "Red", "Orange"),
            (1000, "Orange", "Yellow"),
            (10000, "Yellow", "Blue"),
        ]:
            with patch("ritual.random.choices", return_value=[base]) as roll:
                self.assertEqual(ritual.roll_rarity(threat), base)
                roll.assert_called_once_with((base, upgrade), (0.8, 0.2))
            self.assertEqual(
                {ritual.roll_rarity(threat) for _ in range(100)}, {base, upgrade}
            )
        self.assertIn(ritual.roll_rarity(100000), ("Blue", "Purple"))
        self.assertEqual(ritual.roll_rarity(900000), "Striped Purple")

    def test_bomb_damage_tracks_current_threat(self):
        for n in (1, 9, 15, 25, 30):
            self.r.round = n
            for b in (self.b, self.q.build):
                hp = self.target.hp
                forge.bomb_hit(self.r, b, self.target, self.p.pos)
                self.assertEqual(
                    hp - self.target.hp, 1 + (len(str(self.r.threat)) if b.holy else 0)
                )

    def use(self, job):
        self.b.job = job
        self.p.cool = 0
        hp = self.target.hp
        forge.action(self.r, self.p, 0.7, True)
        return hp - self.target.hp

    def test_knight_reach_after_dash(self):
        self.target.pos = self.p.pos + 3
        self.b.holy = False
        self.assertEqual(self.use("Knight"), 0)
        self.p.pos = 10 + 10j
        self.b.holy = True
        self.assertEqual(self.use("Knight"), 5)
        self.target.pos = self.p.pos + 3.2
        self.assertEqual(self.use("Knight"), 0)

    def test_turret_tracking_and_fire(self):
        self.b.holy = False
        self.use("Engineer")
        device = self.r.devices[0]
        forge.devices(self.r, 0.02)
        self.assertEqual(device.aim, 1)
        self.assertEqual(device.cooldown, 1.25)
        self.assertGreater(device.flash, 0)
        self.target.pos = self.p.pos - 4j
        forge.devices(self.r, 0.2)
        self.assertEqual(device.aim, -1j)
        self.assertEqual(device.flash, 0)
        self.b.holy = True
        hp = self.target.hp
        forge.devices(self.r, 1.1)
        self.assertEqual(len(self.r.firebolts), 1)
        self.assertEqual(device.cooldown, 0.8)
        self.assertEqual(self.target.hp, hp)
        for _ in range(20):
            forge.devices(self.r, 0.02)
        self.assertFalse(self.r.firebolts)
        self.assertEqual(hp - self.target.hp, 5)

    def test_warden_healing_and_radius(self):
        self.b.holy = False
        self.b.maxhp = 6
        self.q.build.maxhp = 10
        for stacks, radius, fraction in [(0, 3, .15), (1, 3.75, .20), (2, 4.5, .25)]:
            self.b.blessings = ["Mastery"] * stacks
            self.p.hp = self.q.hp = 1
            self.q.pos = self.p.pos + radius
            self.use("Warden")
            self.assertAlmostEqual(self.p.hp, 1 + 6 * fraction)
            self.assertAlmostEqual(self.q.hp, 1 + 10 * fraction)
            self.assertEqual(self.q.guard, 2)
            self.q.pos += .01
            self.q.guard = 0
            hp = self.q.hp
            self.use("Warden")
            self.assertEqual((self.q.hp, self.q.guard), (hp, 0))

    def test_warden_upgrades_and_cap(self):
        self.b.blessings = ["Mastery"]
        self.b.ranks.update(Sanctuary=1, Mending=1, Bastion=1)
        self.q.pos = self.p.pos + 6.25
        self.p.hp, self.q.hp = 4.9, 1
        self.use("Warden")
        self.assertEqual(self.p.hp, self.b.maxhp)
        self.assertEqual((self.q.hp, self.q.guard), (3, 4))

    def test_demolitionist_fuses_and_burst(self):
        self.b.job = "Demolitionist"
        for holy, void, scale in [(False, False, 1), (True, False, 1.2), (True, True, 1.3)]:
            self.b.holy, self.b.void = holy, void
            self.g.drop(0)
            _, due, _ = self.g.bombs.pop(self.p.pos)
            self.assertAlmostEqual(self.g.time - due, 2.1 * scale)
        self.p.pos += .5
        self.g.bombs = {7+10j: (1, 0, 1), 13+10j: (0, 0, 1), 14+11j: (0, 0, 1)}
        self.use("Demolitionist")
        self.assertEqual(set(self.g.bombs), {14+11j})
        self.assertEqual(len(self.r.explosions), 2)

    def test_aftershock(self):
        base = self.use("Demolitionist")
        bomb = forge.bomb_damage(self.r, self.b)
        self.assertIn("Aftershock", forge.RARE)
        self.assertIn("Aftershock", [o[0] for o in forge.available_stock(self.b)])
        self.b.ranks["Aftershock"] = 1
        self.assertEqual(self.use("Demolitionist"), 2 * base)
        self.assertEqual(forge.bomb_damage(self.r, self.b), bomb)
        self.assertNotIn("Aftershock", [o[0] for o in forge.available_stock(self.b)])

    def test_stick(self):
        self.b.holy = False
        self.r.foes = [Enemy("Demon", self.p.pos + d) for d in (1, -1, 1.01j)]
        for e in self.r.foes:
            e.hp = 5
        for dt, hp in [(0, 4), (2.5, 4), (.5, 3)]:
            forge.action(self.r, self.p, dt, True)
            self.assertEqual([e.hp for e in self.r.foes], [hp, hp, 5])

    def test_area_abilities(self):
        self.target.pos = self.p.pos + 3.3
        self.assertEqual(self.use("Demolitionist"), 5 * 1.75)
        self.assertEqual(self.p.cool, 5)
        self.assertEqual(self.use("Alchemist"), 4)
        self.assertEqual(self.target.slow, 5)
        self.target.pos = self.p.pos + 1
        self.q.hp = 3
        self.assertEqual(self.use("Warden"), 0)
        self.assertEqual((self.q.guard, self.q.hp), (3, 4.3))
        self.p.guard = 0
        self.assertEqual(self.use("Scout"), 3)
        self.assertEqual((self.p.sprint, self.p.guard), (4, 1))

    def test_turret_power_radius(self):
        device = forge.Device(self.p, self.p.pos + 3, False)
        self.assertTrue(forge.powered(device))
        device.pos += .01
        self.assertFalse(forge.powered(device))
        self.b.ranks["Relay"] = 1
        device.pos = self.p.pos + 5
        self.assertTrue(forge.powered(device))
        device.pos += .01
        self.assertFalse(forge.powered(device))
