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
        self.assertEqual(enc.threat(30), 150_000)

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
            ("Red", 5, 1.25, 3, 1.5, 2),
            ("Orange", 25, 1.35, 10, 2, 4),
            ("Yellow", 125, 1.4, 30, 2.25, 8),
            ("Blue", 1000, 1.5, 100, 2.5, 16),
            ("Purple", 5000, 1.7, 500, 3.5, 32),
            ("Striped Blue", 25000, 1.8, 1000, 4, 64),
            ("Striped Purple", 125000, 1.9, 2000, 5, 128),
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
        self.assertEqual(enc.Spawn("Demon", "Red", "Champion").cost, 25)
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
                total = room.reserve + sum(s.cost for s in room.pending)
                total += sum(
                    enc.Spawn(e.kind, e.spawn_rarity, e.modifier).cost
                    for e in room.guards
                    if not e.boss or (room.style == "Rematch" and e is room.guards[0])
                )
                self.assertEqual(total, room.budget)
                self.assertGreaterEqual(room.budget, enc.threat(number, g.level))
                if room.rules.kind == "Survival":
                    # Simulate the full timer, including its guaranteed key.
                    room.rules.started = True
                    room.rules.elapsed = 30
                self.assertLessEqual(len(room.guards), room.cap)
            boss = next(e for e in r.foes if e.boss and e.room == r.map.last)
            self.assertEqual(boss.kind, enc.milestone(number))
            multiplier = 1 if number == 5 else 1 + len(str(r.threat))
            self.assertEqual(
                boss.hp, 75 * (number // 5) * multiplier * (2 if number == 10 else 1)
            )
            g.players[0].pos = complex(10, r.map.height - 3)
            for _ in range(100):
                for e in r.foes:
                    e.hp = 0
                r.tick(0.01, {})
                if r.foes:
                    self.assertTrue(all(e.returned for e in r.foes))
                    continue
                if not any(room.pending for room in r.map.rooms.values()):
                    break
                r.delta = 3
                r.map.reinforce(r.alive())
                for num, room in r.map.rooms.items():
                    self.assertLessEqual(sum(e.room == num for e in r.foes), room.cap)
            else:
                self.fail("reinforcements stalled")
            keys = r.map.keys + sum(item == "Key" for _, item in r.loot)
            self.assertEqual(keys, sum(not room.hall for room in r.map.rooms.values()))
