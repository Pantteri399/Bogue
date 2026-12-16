"""Run with python -m unittest test_rogue_changes (pygame-ce required)."""
import os
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import random
import unittest

import pygame as pg
import alchemy
import bogue
import chambers
import encounters
import forge
import rogue
import trials


class Progression(unittest.TestCase):
    def setUp(self):
        self.addCleanup(random.setstate, random.getstate())
        random.seed(17)
        self.g = bogue.Game()
        self.g.mute = self.g.rogue = True
        self.g.seats = ["WASD", "Arrows"]
        self.g.start()
        self.r = self.g.run
        self.p, self.q = self.g.players
        self.b = self.p.build
        self.z = self.p.pos

    def test_flask_fuse(self):
        self.b.job = "Alchemist"
        for player in self.g.players:
            player.build.ranks["Quick fuse"] = 1
        self.g.drop(0)
        self.g.drop(1)
        self.assertEqual(self.g.bombs[self.p.pos][1], self.g.bombs[self.q.pos][1])
        self.g.tick(1.84, {})
        self.assertFalse(self.r.pools)
        self.g.tick(.02, {})
        self.assertEqual(len(self.r.pools), 1)
        self.assertEqual(self.r.pools[0].pos, self.z)
        self.assertFalse(self.g.bombs)

    def test_pool_ticks(self):
        r, b = self.r, self.b
        b.job = "Alchemist"
        e = rogue.Enemy("Demon", self.z)
        champ = rogue.Enemy("Demon", self.z, modifier="Champion")
        boss = rogue.Enemy("Slime King", self.z, boss=True)
        r.foes = [e, champ, boss]
        for enemy in r.foes:
            enemy.hp = enemy.maxhp = 100
        self.g.bombs[self.z] = (0, 0, 2)
        self.g.detonate([self.z])
        self.assertEqual(r.pools[0].radius, 2)
        self.q.pos, self.q.hp = self.z, 1
        forge.action(r, self.p, .01, True)
        for _ in range(60):
            alchemy.update(r, 1/60)
        self.assertEqual(e.hp, 97)
        self.assertEqual(self.q.hp, 2.5)
        self.assertEqual([x.pool_speed for x in r.foes], [.7, 1, 1])
        r.pools.clear()
        b.holy = True
        b.ranks.update({"Rapid reaction":1, "Potency":2, "Quickening":1})
        alchemy.spill(r, b, self.z, 2)
        self.assertEqual(r.pools[0].radius, 1.5)
        alchemy.update(r, 1)
        self.assertAlmostEqual(e.hp, 97-5*(4+forge.bonus(r,b)/3))
        self.assertEqual(e.pool_speed, .5)
        self.assertIn("Quickening", self.q.pool_buffs)
        b.void = True
        r.antidotes.clear()
        self.q.hp = 1
        alchemy.update(r, .2)
        self.assertEqual(self.q.hp, 3.3)
        b.ranks["Spillover"] = 1
        alchemy.spill(r, b, self.z, 2)
        self.assertEqual([pool.radius for pool in r.pools[-2:]], [1,1])

    def test_turret(self):
        p, r = self.p, self.r
        p.build.job = "Engineer"
        forge.action(r,p,.66,True)
        d, = r.devices
        self.assertEqual(p.cool, 3.5)
        e = rogue.Enemy("Slime", self.z)
        e.hp = 200
        forge.turret_hit(r,d,e,1)
        self.assertEqual(e.hp,99)
        for holy,void,seconds in [(False,False,10),(True,False,20),(True,True,30)]:
            p.build.holy, p.build.void = holy,void
            p.pos = d.pos
            p.cool = 0
            forge.action(r,p,.08,True)
            forge.action(r,p,.02,False)
            self.assertEqual(d.overcharge,seconds)
            self.assertEqual(p.cool,7)
            p.pos += 6
            self.assertTrue(forge.powered(d))
            forge.devices(r,seconds)
            self.assertFalse(forge.powered(d))

    def test_shields_and_cleave(self):
        self.b.job = "Warden"
        for rank in [0,1]:
            self.b.ranks["Bastion"] = rank
            self.p.cool = 0
            forge.action(self.r,self.p,.02,True)
            self.assertEqual(self.p.guard,3+rank)
        self.b.job = "Knight"
        forge.begin(self.b,1)
        self.b.offers = [("Mastery","",1,{})]
        self.assertTrue(forge.buy(self.b,0))
        self.assertEqual(self.b.ranks["Cleave"],1)

    def test_shop(self):
        b = self.b
        b.bag.update({k:100 for k in ["Coin","Bone","Blood","Point","Artifact"]})
        forge.begin(b,1,merchant=True)
        size = len(b.offers)
        self.assertTrue(forge.buy(b,0))
        name = forge.CORE[0][0]
        self.assertNotIn(name,[o[0] for o in b.offers])
        forge.roll(b)
        self.assertNotIn(name,[o[0] for o in b.offers])
        self.assertEqual(size,len(b.offers))
        for item,_,cap,_ in forge.CORE:
            b.ranks[item] = cap
        forge.begin(b,2,merchant=True)
        self.assertEqual(size,len(b.offers))

    def test_contact_and_bombs(self):
        self.g.bombs[self.z+1]=(0,0,1)
        e=rogue.Enemy("Demon",self.z+1)
        self.r.foes=[e]
        self.g.walk(self.p,1)
        self.assertAlmostEqual(abs(self.p.pos-e.pos),0)
        self.r.tick(.01,{})
        self.assertEqual(self.p.hp,3.5)

    def test_key_does_not_clear_room(self):
        r=self.r
        m=r.map
        room=m.rooms[1]
        door=next(d for d in m.doors if 1 in d.targets)
        room.pending=[]
        room.rules=trials.Rules()
        a,b=[rogue.Enemy("Demon",self.z+j,room=1) for j in (0,2)]
        a.hp,a.key=0,1
        r.foes=[a,b]
        r.tick(.01,{})
        self.assertIn(b,r.foes)
        m.keys=1
        self.assertFalse(m.ready(door))
        self.assertEqual(len(list(chambers.tracking_targets(r))),1)
        b.hp=0
        r.tick(.01,{})
        self.assertTrue(m.ready(door))
        room.pending.append(encounters.Spawn("Demon"))
        self.assertFalse(m.ready(door))

    def test_tracking(self):
        r = self.r
        boss = rogue.Enemy("Bone Emperor", self.z+3, room=1, boss=True)
        boss.awake = True
        r.foes = [boss] + [rogue.Enemy("Demon", self.z+i, room=1) for i in range(4)]
        self.assertEqual(list(chambers.tracking_targets(r)), [(boss, True)])
        r.foes = r.foes[:3]
        self.assertEqual(len(list(chambers.tracking_targets(r))), 3)
        canvas = pg.Surface((882, 630))
        chambers.pointers(r, canvas, lambda z: (1400, 900))
        self.assertTrue(pg.mask.from_threshold(canvas,pg.Color("#ff4858"),(1,1,1,255)).count())
        self.assertTrue(pg.mask.from_threshold(canvas,pg.Color("#ffdd71"),(1,1,1,255)).count())

    def test_pointers_follow_camera_edges(self):
        r = self.r
        r.foes = [rogue.Enemy("Demon", self.z, room=1)]
        arena = pg.Surface((882, 630), pg.SRCALPHA)
        for pos in [(0, 0), (881, 629), (440, 315)]:
            chambers.pointers(r, arena, lambda z: pos)
            self.assertEqual(pg.mask.from_surface(arena).count(), 0)
        for pos in [(-1, 0), (0, -1), (882, 315), (440, 630)]:
            arena.fill((0, 0, 0, 0))
            chambers.pointers(r, arena, lambda z: pos)
            self.assertGreater(pg.mask.from_surface(arena).count(), 0)
        boss = rogue.Enemy("Bone Emperor", self.z, room=1, boss=True)
        boss.awake = True
        r.foes.append(boss)
        arena.fill((0, 0, 0, 0))
        chambers.pointers(r, arena, lambda z: (440, 315))
        self.assertTrue(pg.mask.from_threshold(arena,pg.Color("#ff4858"),(1,1,1,255)).count())
        self.assertFalse(pg.mask.from_threshold(arena,pg.Color("#ffdd71"),(1,1,1,255)).count())

    def test_final_hidden_enemies_pursue(self):
        r = self.r
        self.g.crates.clear()
        self.g.floor = {complex(x, y) for x in range(24) for y in range(16)}
        self.p.pos = self.q.pos = 2+7j
        mimic = rogue.Enemy("Mimicling", 18+6j, room=1)
        digger = rogue.Enemy("Burrower", 18+9j, room=1)
        digger.cast, digger.timer = "Dig", 1
        r.foes = [mimic, digger, rogue.Enemy("Slime", 20+1j, room=1),
                  rogue.Enemy("Demon", 19+2j, room=1)]
        r.tick(.01,{})
        self.assertFalse(mimic.revealed)
        self.assertEqual(digger.cast, "Dig")
        r.foes[-1].hp = 0
        r.tick(.01,{})
        self.assertTrue(mimic.revealed)
        self.assertFalse(digger.cast)
        for enemy in (mimic, digger):
            old = abs(enemy.pos-self.p.pos)
            r.update_enemy(enemy, .05)
            self.assertLess(abs(enemy.pos-self.p.pos),old)
            enemy.pos = self.p.pos + 1
            r.update_enemy(enemy, .05)
            self.assertEqual(enemy.cast, "Bash")

    def test_wave_order_and_capacity(self):
        for height,cap in [(21,12),(33,30)]:
            room=chambers.Room(1,0,pg.Rect(0,0,21,height),cap=cap)
            room.floor={complex(x,y) for x in range(21) for y in range(height)}
            room.key_count=2
            room.pending=[encounters.Spawn("Demon",color) for color in ("Yellow","Red","Orange")]
            room.pending += [encounters.Spawn("Slime")]*40
            chambers.schedule(room)
            self.assertEqual([s.rarity for s in room.pending if s.keys],["Orange","Yellow"])
            group=chambers.deploy(room,rogue.Enemy,[],set(),[])
            self.assertEqual(len(group),cap)
            self.assertTrue(all(e.kind=="Slime" for e in group))
            self.r.top=self.r.left=0
            batch=chambers.deploy(room,rogue.Enemy,[],set(),[],run=self.r)
            self.assertTrue(batch)
            self.assertTrue(all(chambers.offscreen(self.r,e.pos) for e in batch))

    def test_survival_timeout(self):
        r=self.r
        room=r.map.rooms[1]
        room.rules=trials.Rules(kind="Survival",started=True,elapsed=29.99)
        room.pending=[]
        enemy=rogue.Enemy("Slime",self.z,room=1)
        r.foes=[enemy]
        r.delta=.1
        trials.tick(r.map,r.alive())
        self.assertEqual(r.foes,[enemy])
        self.assertFalse(room.rules.done)
        r.foes.clear()
        trials.tick(r.map,r.alive())
        self.assertTrue(room.rules.done)
        self.assertEqual(r.map.keys,0)  # Only the carrier drops a key.


if __name__ == "__main__":
    unittest.main()
