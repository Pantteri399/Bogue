import random
import unittest

import advanced
import encounters
import forge
import tactics
from rogue import Enemy, XP
from test_rogue import start


class Update(unittest.TestCase):
    def setUp(self):
        self.addCleanup(random.setstate, random.getstate())
        random.seed(314)
        self.g = start(2)
        self.r = self.g.run
        self.p = self.g.players[0]

    def test_loot_xp(self):
        for rarity, stats in encounters.RARITIES.items():
            for b in self.r.builds:
                b.level = 1000
                b.xp = 0
            self.r.builds[1].ranks["Scholar"] = 1
            self.r.gain(Enemy("Demon", 0, rarity=rarity))
            reward = XP["Demon"] * stats.loot
            self.assertEqual(self.r.xp, reward)
            self.assertEqual(self.r.builds[1].xp, round(reward * 1.25))
            self.assertEqual(self.r.popups[-1][1], reward)

    def test_merchant_and_rematch(self):
        self.assertIn(len(self.r.map.rooms), range(4, 9))
        self.assertEqual(self.r.map.vault.kind, "Merchant")
        self.assertEqual(self.r.map.vault.state, "open")
        self.assertEqual(encounters.threat(1, 3), 25)
        for _ in range(10):
            group = encounters.plan(225, 6, "Rematch", [encounters.VORGRIM])
            self.assertEqual(group[0].kind, encounters.VORGRIM)
            self.assertNotEqual(group[0].rarity, "Gray")

    def test_slimes(self):
        r = self.r
        r.round = 9
        r.next_round()
        for n in r.map.rooms:
            r.map.open_room(n)
        room = r.map.rooms[r.map.last]
        king = room.guards[0]
        self.assertEqual(len(king.family), 2)
        self.p.pos = king.pos + 3j
        advanced.seal(r)
        self.assertTrue(r.gates)
        self.assertFalse(r.gates & self.g.floor)
        self.assertTrue(all(tactics.cell(e.pos) in room.floor for e in r.foes))
        tactics.hit(king, king.maxhp * 0.5, 0)
        tactics.phase_change(r, king)
        self.assertEqual(len(king.family), 4)
        tactics.hit(king.family[2], king.maxhp * 0.25, 0)
        tactics.phase_change(r, king)
        self.assertTrue(all(e.cast == "Merge" for e in king.family))
        self.p.pos = king.mark
        self.p.hp = 100
        self.p.immune = 0
        advanced.merge(r, king, 1)
        self.assertEqual(len(king.family), 1)
        self.assertEqual(self.p.hp, 100 - 3 * king.power)
        self.assertEqual(self.p.stunned, 1)
        self.assertEqual(len(r.shots), 16)
        tactics.hit(king, king.maxhp * 0.1, 0)
        tactics.phase_change(r, king)
        self.assertEqual(r.flood, room.floor)
        king.hp = 0
        advanced.seal(r)
        self.assertTrue(r.gates <= self.g.floor)
        self.assertFalse(r.flood)

    def test_dimension(self):
        r, p = self.r, self.p
        old = self.g.floor
        demon = Enemy("Thamiel", p.pos, rarity="Orange")
        r.foes = [demon]
        demon.hp = 0
        self.g.tick(0.02, {})
        self.g.drop(0)
        self.assertTrue(r.dimension)
        self.assertEqual(len({z.real for z in self.g.floor}), 11)
        boss = r.foes[0]
        boss.intro = 0
        for hp, n in ((0.75, 2), (0.5, 4), (0.25, 4)):
            boss.hp = boss.maxhp * hp
            self.g.tick(0.01, {})
            self.assertEqual(len(r.foes), 1 + n)
            self.assertTrue(all(e.rarity == "Orange" for e in r.foes))
        self.assertEqual(len(r.shots), 4)
        boss.hp = 0
        p.pos = boss.pos
        for _ in range(6):
            self.g.tick(0.1, {})
        self.assertTrue(p.build.void)
        self.assertEqual(forge.bonus(r, p.build), 2 * len(str(r.threat)))
        self.assertIs(self.g.floor, old)

    def test_sentry_windup(self):
        r, p = self.r, self.p
        r.portals[p.pos] = "Orange"
        self.g.drop(0)
        e = Enemy("Void Sentry", p.pos - 2, rarity="Orange")
        p.hp, p.immune = 20, 0
        r.update_enemy(e, 0.01)
        self.assertEqual(e.timer, 1.5)
        r.update_enemy(e, 1.49)
        self.assertEqual(p.hp, 20)
        r.update_enemy(e, 0.02)
        self.assertEqual(p.hp, 10)

    def test_advanced_thresholds(self):
        self.g.level = 0
        for kind in list(encounters.BOSSES)[2:]:
            e = Enemy(kind, 0, boss=True)
            for phase, fraction in enumerate((0.75, 0.5, 0.25, 0.15), 2):
                e.hp = fraction * e.maxhp
                tactics.phase_change(self.r, e)
                self.assertEqual(e.phase, phase)

    def test_skill(self):
        r, p = self.r, self.p
        r.job = "Machinegunner"
        self.assertEqual(len(forge.EXTRA[r.job]), 15)
        r.foes.clear()
        pos = p.pos
        seat = self.g.seats[0]
        r.buttons.add(seat)
        for _ in range(149):
            self.g.tick(0.01, {seat: 1})
        self.assertEqual(p.pos, pos)
        self.assertFalse(r.throws)
        self.g.tick(0.01, {seat: 1})
        self.assertEqual(len(r.throws), 1)
        r.buttons.clear()
        self.g.tick(0.01, {})
        self.assertEqual(p.charge, 0)
        r.job = "Scout"
        r.apply(p)
        self.assertEqual(p.dash_max, 3)
        forge.action(r, p, 0.01, True)
        self.assertFalse(r.fields)

    def test_collision_and_rebound(self):
        r, p = self.r, self.p
        self.g.floor = set(range(10))
        self.g.crates.clear()
        p.pos = 0
        self.g.players[1].pos = 3
        r.foes = [Enemy("Caterpillar", 2)]
        self.g.walk(p, 4)
        self.assertLess(p.pos, 1.4)
        king = Enemy(advanced.KING, 5)
        r.shots = [(9.45, 4, 2, 5, king)]
        self.g.tick(0.03, {})
        self.assertEqual(len(r.shots), 2)
        for _, v, _, damage, _ in r.shots:
            self.assertEqual(damage, 3)
            self.assertLess(v.real, 0)
            self.assertAlmostEqual(abs(v.imag), -v.real)
