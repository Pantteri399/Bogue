"""Integration checks for directional maps, side rooms and ritual attacks."""

import random
import unittest
from unittest.mock import patch

import encounters
import chambers
import tactics
from rogue import Enemy
from test_rogue import start


class BossHealth(unittest.TestCase):
    def test_thamiel_health(self):
        for level, hp in enumerate((20, 30, 50, 75)):
            for rarity, stats in encounters.RARITIES.items():
                boss = Enemy("Thamiel", 0, rarity=rarity)
                encounters.configure_boss(boss, level)
                self.assertEqual(boss.hp, hp * stats.health)
                self.assertEqual(boss.maxhp, boss.hp)


class Expedition(unittest.TestCase):
    def setUp(self):
        self.addCleanup(random.setstate, random.getstate())
        random.seed(377)
        self.g = start(4)
        self.r = self.g.run

    def test_turns_and_exit(self):
        for side in (-1, 1):
            steps = [side, -1j, -side]
            self.r.foes.clear()
            with patch("chambers.route", return_value=steps):
                m = self.r.map = chambers.Chambers(self.r, Enemy, 4, False)
            self.assertEqual([d.direction for d in m.doors[:-1]], steps)
            for door in m.doors[:-1]:
                self.assertTrue(m.exposed(door))
                p = self.g.players[0]
                p.pos = door.tiles[0] - door.direction
                self.assertIn(p.pos, self.g.floor)
                if m.pending(door):
                    m.keys = 1
                    m.process([p])
                    self.assertEqual(m.keys, 0)
                self.assertTrue(set(door.tiles) <= self.g.floor)
                self.assertIn(door.tiles[0] + door.direction, self.g.floor)
            self.assertTrue(m.exposed(m.exit))
            self.assertEqual(m.exit.center.real, 10.5)

    def test_wide_crates(self):
        pairs = self.r.map.pairs
        starts = [z for z in self.g.crates if pairs.get(z) == z + 1]
        self.assertGreaterEqual(len(starts), 2)
        for index, z in enumerate(starts[:2]):
            self.assertFalse(self.g.free(z))
            self.assertFalse(self.g.free(z + 1))
            if index:
                self.r.bone_hit(z)
                self.assertIn(z + 1, self.g.crates)
                self.r.bone_hit(z + 1)
            else:
                self.r.break_box(z)
            self.assertTrue(self.g.free(z))
            self.assertTrue(self.g.free(z + 1))
        self.assertEqual(len(self.r.loot), 2)

    def hall(self):
        r = self.r
        r.defeated.add(encounters.VORGRIM)
        r.foes.clear()
        with patch("vault.random.random", return_value=0.8):
            m = r.map = chambers.Chambers(r, Enemy, 4, True, start_hall=True)
        r.foes.clear()
        shrine = m.rooms[1].shrine
        self.assertIn(shrine.treasure, m.chests)
        self.assertIn(shrine.treasure, self.g.floor)
        self.assertTrue(shrine.gate <= self.g.floor)
        self.assertIsNone(shrine.demon)
        self.assertFalse(shrine.tick(r, r.alive()))
        return shrine

    def awaken(self, rarity):
        self.r.round = 5
        h = self.hall()
        self.g.players[0].pos = h.center
        with patch("ritual.roll_rarity", return_value=rarity):
            self.g.tick(0.01, {})
        self.assertFalse(h.gate & self.g.floor)
        self.assertTrue(all(abs(p.pos - h.center) < 4 for p in self.g.players))
        self.assertEqual(sum(e.kind == "Demon" for e in self.r.foes), 2)
        return h

    def cast(self, e):
        e.intro = 0
        e.cooldown = 0
        self.r.update_enemy(e, 0.01)
        self.assertTrue(e.cast)
        self.r.update_enemy(e, 1)
        self.assertFalse(e.cast)

    def test_gray_slam_volley_and_unlock(self):
        h = self.awaken("Gray")
        e = h.demon
        self.assertEqual(e.hp, (20, 30, 50, 75)[self.g.level])
        self.assertEqual(e.power, (1, 1.5, 2, 2.5)[self.g.level])
        p, q = self.g.players[:2]
        p.immune = q.immune = 0
        p.pos = e.pos - 1
        self.cast(e)
        tactics.fields(self.r, 0.02)
        self.assertEqual((p.hp, q.hp), (5 - e.power, 5))
        self.assertFalse(any(f.kind == "Bat" for f in self.r.foes))
        self.cast(e)
        shots = self.r.shots
        self.assertEqual(len(shots), 6)
        for j, (z, v, t, damage, source) in enumerate(shots):
            self.assertIs(source, e)
            self.assertEqual(damage, e.power)
            if j:
                self.assertAlmostEqual(abs(v - shots[j - 1][1]), 2.58819045)
            self.assertAlmostEqual(abs(v), 5)
        self.r.foes = [e]
        q.pos = e.pos + shots[2][1] * 0.4
        for _ in range(9):
            self.g.tick(0.05, {})
        self.assertEqual(q.hp, 5 - e.power)
        e.hp = 0
        self.g.tick(0.01, {})
        self.assertTrue(h.gate <= self.g.floor)
        self.assertNotIn(e, self.r.foes)

    def test_every_colored_slam(self):
        for rarity in ("Red", "Orange", "Yellow", "Blue"):
            e = self.awaken(rarity).demon
            for n in (4, 4):
                self.cast(e)
                self.cast(e)
                bats = [a for a in self.r.foes if a.kind == "Bat"]
                self.assertEqual(len(bats), n)
                self.assertTrue(all(a.rarity == rarity for a in bats))

    def test_crucifix_is_personal_and_persists(self):
        h = self.awaken("Blue")
        self.assertEqual(h.demon.kind, "Thamiel")
        h.demon.hp = 0
        self.g.tick(0.02, {})
        drops = [(z, item) for z, item in self.r.loot if item == "Sacred Crucifix"]
        self.assertEqual(len(drops), 1)
        p, q = self.g.players[:2]
        q.pos = drops[0][0]
        self.g.tick(0.51, {})
        self.assertTrue(q.build.holy)
        self.assertFalse(p.build.holy)
        self.assertNotIn(drops[0], self.r.loot)
        self.r.loot.append(drops[0])
        self.g.tick(0.51, {})
        self.assertEqual(q.build.bag["Crucifix"], 1)
        self.r.next_round()
        self.assertTrue(q.build.holy)
        self.assertFalse(p.build.holy)
