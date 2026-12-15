import random
import unittest
from unittest.mock import patch

import encounters as enc
from rogue import Enemy
from test_rogue import start


class EncounterTests(unittest.TestCase):
    def setUp(self):
        state = random.getstate()
        self.addCleanup(random.setstate, state)
        random.seed(85)

    def test_curve(self):
        budgets = [enc.threat(i) for i in range(1, 31)]
        self.assertEqual(budgets[:10], [1, 26, 61, 101, 150, 225, 340, 500, 750, 1000])
        self.assertTrue(all(a < b for a, b in zip(budgets, budgets[1:])))
        for level in range(4):
            self.assertEqual(enc.threat(10, level), 1000)
            self.assertEqual(enc.threat(30, level), 6_666_666)
            self.assertGreater(enc.threat(31, level), enc.threat(30, level))
        self.assertEqual(enc.grouped(enc.threat(30)), "6 666 666")

    def test_boss_threat_bonus(self):
        for number, digits in ((5, 0), (6, 3), (10, 4), (30, 7)):
            boss = Enemy("Slime King", 0, boss=True)
            enc.configure_boss(boss, 3)
            hp, power = boss.maxhp, boss.power
            enc.scale_boss(boss, number, 3)
            self.assertAlmostEqual(boss.power, power * (1 + .2 * digits))
            self.assertAlmostEqual(boss.maxhp, hp * (1 + digits) * (1 + .2 * digits))
            self.assertEqual(boss.hp, boss.maxhp)

    def test_spending(self):
        for number in range(1, 31):
            for style in enc.STYLES:
                budget = enc.threat(number)
                group = enc.plan(budget, number, style)
                self.assertEqual(sum(s.cost for s in group), budget)
                if number <= 5:
                    self.assertFalse(any(s.kind == "Big Demon" for s in group))
        self.assertTrue(
            any(
                s.kind == "Big Demon"
                for _ in range(100)
                for s in enc.plan(20, 6, "Elites")
            )
        )
        self.assertEqual(enc.plan(5, 6, "Champion")[0].modifier, "Champion")

    def test_cost_and_stats(self):
        for name, cost, speed, hp, damage, loot in [
            ("Gray", 1, 1, 1, 1, 1),
            ("Red", 7, 1.25, 3, 2, 2),
            ("Orange", 34, 1.35, 10, 4, 4),
            ("Yellow", 169, 1.4, 30, 5, 8),
            ("Blue", 1350, 1.5, 100, 6, 16),
            ("Purple", 6750, 1.7, 500, 8, 32),
            ("Striped Blue", 33750, 1.8, 1000, 10, 64),
            ("Striped Purple", 168750, 1.9, 2000, 12, 128),
            ("Dark", 843750, 2, 4000, 16, 256),
            ("Demonic", 4218750, 2.1, 8000, 20, 512),
        ]:
            for kind, base in zip(
                ("Slime", "Demon", "Skeleton", "Big Demon"), (1, 1, 5, 20)
            ):
                self.assertEqual(enc.Spawn(kind, name).cost, cost * base)
            e = Enemy("Demon", 0, rarity=name)
            self.assertEqual(
                (e.stats.speed, e.hp, e.stats.damage, e.drops),
                (speed, hp, damage, loot),
            )
        self.assertEqual(enc.Spawn("Demon", "Red", "Champion").cost, 35)
        e = Enemy("Demon", 0, rarity="Red", modifier="Champion")
        self.assertEqual((e.hp, e.drops), (10, 20))

    def test_damage_survives_shooter_death(self):
        g = start()
        r = g.run
        p = g.players[0]
        g.floor = {complex(x, y) for x in range(21) for y in range(15)}
        g.crates.clear()
        p.pos = 10 + 8j
        e = Enemy("Skeleton", 10 + 6j, rarity="Yellow")
        r.foes = [e]
        r.update_enemy(e, 0.01)
        r.foes.clear()
        for _ in range(8):
            r.tick(0.05, {})
        self.assertEqual(p.hp, 2.8)

    def test_fractional_hp_and_loot(self):
        g = start()
        g.run.ranks["Echo"] = 1
        e = Enemy("Demon", 10 + 3j, rarity="Red")
        e.hp = 2
        g.run.foes = [e]
        g.bombs[e.pos] = (0, g.time, 1)
        g.tick(0.01, {})
        self.assertEqual(e.hp, 0.5)
        g.bombs[e.pos] = (0, g.time, 1)
        with patch("rogue.random.random", return_value=0):
            g.tick(0.01, {})
        self.assertEqual(g.run.loot.count((e.pos, "Blood")), 2)

    def test_reinforcements_and_keys(self):
        g = start(4)
        r = g.run
        for number in (5, 10, 15, 20, 25, 30):
            r.round = number - 1
            r.next_round()
            for num, room in r.map.rooms.items():
                r.map.open_room(num)
                if room.hall:
                    continue
                queue = room.pending + room.rules.extra + sum(room.rules.waves, [])
                total = room.reserve + sum(s.cost for s in queue)
                total += sum(
                    enc.Spawn(e.kind, e.spawn_rarity, e.modifier).cost
                    for e in room.guards
                    if not e.boss or (room.style == "Rematch" and e is room.guards[0])
                )
                self.assertEqual(total, room.budget)
                self.assertGreaterEqual(room.budget, enc.threat(number, g.level))
                if room.rules.kind == "Survival":
                    # Queue all the timed waves, then defeat their key carriers.
                    room.rules.started = True
                    room.rules.elapsed = 30
                self.assertLessEqual(len(room.guards), room.cap)
            boss = next(e for e in r.foes if e.boss and e.room == r.map.last)
            self.assertEqual(boss.kind, enc.milestone(number))
            self.assertEqual(boss.hp, 225 * 4 ** (number // 5 - 1))
            g.players[0].pos = complex(10, r.map.height - 3)
            # Larger budgets can require more than 100 waves at the room cap.
            max_queue = max(len(room.pending) for room in r.map.rooms.values())
            for _ in range(100 + max_queue):
                previous = {id(e) for e in r.foes}
                for e in r.foes:
                    e.hp = 0
                r.tick(0.01, {})
                if r.foes:
                    self.assertTrue(all(e.returned for e in r.foes if id(e) in previous))
                    continue
                if not any(room.pending for room in r.map.rooms.values()):
                    break
                r.delta = 3
                r.map.reinforce(r.alive())
                for num, room in r.map.rooms.items():
                    self.assertLessEqual(sum(e.room == num for e in r.foes), room.cap)
            else:
                self.fail("reinforcements stalled")
            keys = r.map.keys + sum(item == "Key" for _, item in r.visible_loot())
            self.assertEqual(keys, sum(not room.hall for room in r.map.rooms.values()) + 2)
