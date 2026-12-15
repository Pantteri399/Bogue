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

    def test_passive_regeneration(self):
        p, q = self.g.players
        p.hp, q.hp = 3, 4.9
        for _ in range(59):
            self.g.tick(1 / 60, {})
        self.assertEqual((p.hp, q.hp), (3, 4.9))
        self.g.tick(1 / 60, {})
        self.assertEqual((p.hp, q.hp), (3.1, 5))
        for _ in range(60):
            self.g.tick(1 / 60, {})
        self.assertEqual((p.hp, q.hp), (3.2, 5))
        q.alive, q.hp = False, 0
        for _ in range(60):
            self.g.tick(1 / 60, {})
        self.assertEqual((p.hp, q.hp), (3.3, 0))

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
        self.assertIn(len(self.r.map.rooms), range(12, 21))
        self.assertEqual(self.r.map.vault.kind, "Merchant")
        m = self.r.map
        self.assertEqual(m.vault.state, "hidden")
        self.assertFalse(m.vault.inside & self.g.floor)
        self.assertIn(m.vault.room, m.ends)
        m.open_room(m.vault.room)
        self.assertEqual(m.vault.state, "open")
        self.assertTrue(m.vault.inside <= self.g.floor)
        self.assertFalse(m.vault.inside & m.rooms[m.vault.room].floor)
        self.assertTrue(self.r.fits(Enemy("Slime", 0), m.vault.center))
        self.assertEqual([encounters.threat(i, 3) for i in range(1, 6)], [10, 35, 85, 125, 150])
        for _ in range(10):
            group = encounters.plan(225, 6, "Rematch", [encounters.VORGRIM])
            self.assertEqual(group[0].kind, encounters.VORGRIM)
            self.assertNotEqual(group[0].rarity, "Gray")

    def test_multiple_secrets(self):
        r = self.r
        for _ in range(10):
            r.next_round()
            if len(r.map.vaults) == 3:
                break
        self.assertEqual(len(r.map.vaults), 3)
        r.job = "Scout"
        for secret in r.map.vaults:
            r.map.open_room(secret.room)
            self.p.pos = secret.door+1
            self.p.cool = 0
            forge.action(r, self.p, .01, True)
            self.assertTrue(secret.revealed)
            r.blast(self.p.pos, 1)
            self.assertEqual(secret.state, "open")
            self.assertTrue(secret.inside <= self.g.floor)

    def test_foyer(self):
        from unittest.mock import patch

        r, g = self.r, self.g
        r.next_round()
        gate = r.map.gate
        self.assertIn(gate, g.crates)
        self.assertTrue(r.foes)
        with patch.object(r, "update_enemy") as update:
            g.tick(.01, {})
            update.assert_not_called()
            g.bombs[gate + 1j] = (0, g.time, 1)
            g.tick(.01, {})
            self.assertNotIn(gate, g.crates)
            update.assert_called()

    def test_coins_and_level_points(self):
        import vault
        from unittest.mock import patch

        b = self.p.build
        b.blessings.append("Prosperity")
        self.assertEqual(b.credit_coins(5), 7)
        self.assertEqual(b.credit_loot("Coin", 1), 2)
        self.assertEqual(b.bag["Coin"], 9)
        self.r.round = 5
        self.g.level = 3
        with patch("vault.random.randrange", return_value=99):
            vault.toss(self.r, self.p.pos, ruby=True)
            vault.toss(self.r, self.p.pos, ruby=True)
        self.assertEqual((b.bag["Point"], b.maxhp), (0, 5))
        b.xp = 45
        self.r.gain(Enemy("Slime", 0))
        self.assertEqual((b.level, b.bag["Point"], b.maxhp), (3, 2, 6))

    def test_point_health(self):
        b = self.p.build
        b.xp = b.threshold - 1
        self.r.gain(Enemy("Slime", 0))
        self.assertEqual((b.maxhp, self.p.hp), (5.5, 5.5))
        b.bag["Point"] -= 1
        b.ranks["Capacity"] += 1
        b.apply(self.p)
        self.assertEqual(b.maxhp, 5.5)

    def test_optional_encounters(self):
        r = self.r
        r.defeated = set(encounters.BOSSES)
        for _ in range(40):
            r.round = 10
            r.next_round()
            m = r.map
            count = sum(v.mimic for v in m.vaults)
            for room in m.rooms.values():
                self.assertFalse(room.floor & m.secret_tiles)
                count += int(room.hall)
                count += sum(e.kind in encounters.BOSSES and
                             (not hasattr(e, "family") or e is e.family[0])
                             for e in room.guards + room.pending)
            self.assertLessEqual(count, 1)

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
