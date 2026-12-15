import random
import unittest

import pygame as pg
import encounters
import chambers
import simulator
import tactics
import trials
from rogue import Enemy
from test_rogue import start


class RoomTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(random.setstate, random.getstate())
        random.seed(181)
        self.g = start()
        self.r = self.g.run
        self.m = self.r.map
        self.room = self.m.rooms[1]
        self.center = complex(*self.room.bounds.center)
        self.p = self.g.players[0]
        self.p.pos = self.center
        self.r.delta = .1
        self.e = Enemy("Demon", self.center + 3, room=1)
        self.r.foes = [self.e]
        self.room.pending.clear()

    def step(self, dt):
        self.r.delta = dt
        trials.tick(self.m, [self.p])

    def test_depth_and_rosters(self):
        for number in (1, 2, 5, 6, 12, 19, 30):
            m = simulator.generate(number, number % 4)
            self.assertEqual(m.rooms[m.last].rules.depth, m.shortest+1)
            for door in m.doors[:-1]:
                a, b = [m.rooms[i] for i in door.targets]
                self.assertEqual(b.rules.depth, a.rules.depth+1)
                self.assertIn(b.rules.branch, range(5))
                if b.hall:
                    continue
                kinds = {e.kind for e in b.guards+b.pending+b.rules.extra}
                self.assertIn(len(kinds), range(1,4))
                self.assertEqual(sum(b.rules.odds), 100)
                if b.number in m.ends:
                    self.assertEqual(b.rules.odds, (35,45,20))
        rules = trials.Rules(9,4)
        self.assertAlmostEqual(rules.scale, 5.1)
        self.assertAlmostEqual(rules.health, 1.4)
        self.assertAlmostEqual(rules.damage, 1.35)

    def test_all_effects_render(self):
        pg.font.init()
        screen = pg.Surface((640,480))
        for kind in trials.TYPES:
            self.room.rules = trials.Rules(kind=kind, mods=("Gravity",))
            self.step(1)
            self.step(1.1)
            xy = lambda z: (320+int((z-self.center).real*20),240+int((z-self.center).imag*20))
            trials.ground(self.m, screen, xy)
            trials.overlay(self.m, screen, xy, lambda size: pg.font.Font(None,size))
            if kind in ("Frozen","Toxic","Inferno"):
                self.assertTrue(self.room.rules.marks)
            if kind == "Frozen":
                self.assertTrue(self.m.ice)
            self.m.ice.clear()
            self.m.sealed = None

    def test_survival_timer_and_key(self):
        rules = self.room.rules = trials.Rules(kind="Survival")
        self.room.pending = [encounters.Spawn("Demon")]
        rules.prepare(self.room)
        self.room.guards.clear()
        chambers.schedule(self.room)
        self.room.pending.clear()
        self.step(6)
        self.assertEqual(len(self.room.pending), 2)
        self.assertEqual(self.m.sealed, 1)
        self.step(23.9)
        self.assertFalse(rules.done)
        self.step(.1)
        self.assertEqual(self.m.sealed, 1)
        self.assertEqual(self.r.foes, [self.e])
        self.assertEqual(sum(s.keys for s in self.room.pending), self.room.key_count)
        self.room.pending.clear()
        self.r.foes.clear()
        self.step(.1)
        self.assertIsNone(self.m.sealed)
        self.assertTrue(rules.done)
        self.assertFalse(self.room.pending or self.r.foes)
        self.step(1)
        self.assertEqual(self.m.keys, 0)  # No free key for waiting out the timer.

    def test_seal_and_release(self):
        self.room.rules.kind = "Arena"
        self.m.open_room(self.m.doors[0].targets[1])
        self.step(.1)
        bars = self.m.bars.copy()
        self.assertTrue(bars)
        self.assertFalse(bars & self.g.floor)
        self.r.foes.remove(self.e)
        self.step(.1)
        self.assertTrue(bars <= self.g.floor)

    def test_graveyard_and_reinforcements(self):
        self.room.rules = trials.Rules(kind="Graveyard", mods=("Reinforcements", "Swarm"))
        self.room.pending = [encounters.Spawn("Demon")]*2
        self.room.rules.prepare(self.room)
        self.assertEqual(len(self.room.pending), 3)
        self.assertTrue(trials.death(self.m, self.e))
        self.assertFalse(trials.death(self.m, self.e))
        self.assertTrue(self.room.rules.extra)
        trials.death(self.m, self.e)
        self.assertEqual(len(self.room.pending), 4)
        self.assertFalse(self.room.rules.extra)

    def test_modifiers_and_blood(self):
        rules = self.room.rules = trials.Rules(kind="Blood", mods=(
            "Armored", "Frenzy", "Regeneration", "Explosive"))
        rules.adjust(self.e)
        self.assertAlmostEqual(self.e.attack_rate, 1.25)
        tactics.hit(self.e, .5, self.center)
        self.assertAlmostEqual(self.e.hp, .6)
        self.step(1)
        self.assertAlmostEqual(self.e.hp, .61)
        self.assertGreater(self.e.power, 1)
        trials.death(self.m, self.e)
        self.p.pos = self.e.pos
        self.step(.5)
        self.assertEqual(self.p.hp, 5)
        self.step(.5)
        self.assertEqual(self.p.hp, 4)

    def test_sacrifice_once(self):
        self.room.rules.kind = "Sacrifice"
        self.room.rewarded = True
        self.g.drop(0)
        self.assertEqual(self.p.hp, 4)
        self.assertIn(self.center, self.m.chests)
        self.assertFalse(self.g.bombs)
        self.m.chests.clear()
        self.assertFalse(trials.sacrifice(self.m, self.p))

    def test_lab_summary(self):
        lab = simulator.Lab()
        lab.simulate()
        lab.batch.sample(lab.map)
        self.assertEqual(sum(lab.batch.types.values()), len(lab.map.rooms))
        self.assertGreater(lab.batch.coins, 0)
        lab.select(lab.map.rooms[1])
        self.assertTrue(lab.roster)
        self.assertFalse(lab.running)
