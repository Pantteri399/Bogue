"""Small seeded arenas exercise the real Rogue simulation and Forge."""

import random
import unittest
from unittest.mock import patch

import encounters as enc
import forge
import tactics
from rogue import Enemy
from test_rogue import start


class Arena(unittest.TestCase):
    def setUp(self):
        self.addCleanup(random.setstate, random.getstate())
        random.seed(741)
        self.g = g = start(2)
        self.r = r = g.run
        self.p, self.q = g.players
        self.p.pos = 10 + 8j
        self.q.pos = 16 + 9j
        g.floor = {complex(x, y) for x in range(21) for y in range(1, 31)}
        g.crates.clear()
        r.map.rooms[1].floor = g.floor.copy()
        r.map.vault.inside = set()
        r.foes.clear()
        r.map.chests.clear()

    def foe(self, name, pos=10 + 4j, **kwargs):
        e = Enemy(name, pos, room=1, **kwargs)
        self.r.foes.append(e)
        return e

    def test_camera_edges(self):
        self.p.pos = 10 + 3j
        self.q.pos = 10 + 15j
        self.g.walk(self.q, 7j)
        self.r.follow_party()
        self.assertEqual(self.r.view, 15)
        self.assertGreater(self.q.pos.imag, 16)
        self.assertLess(self.q.pos.imag, self.r.top + 14)
        self.assertGreaterEqual(self.p.pos.imag, self.r.top + 0.3)
        self.g.walk(self.p, 2j)
        self.g.walk(self.q, 2j)
        self.assertGreater(self.q.pos.imag, 18)
        self.p.pos, self.q.pos = 1 + 8j, 18 + 8j
        self.g.floor.update(complex(x, 8) for x in range(21, 31))
        self.g.walk(self.q, 10)
        self.assertLessEqual(self.q.pos.real - self.p.pos.real, 19.8)
        self.p.alive = False
        self.g.walk(self.q, 4)
        self.assertGreater(self.q.pos.real, 24)

    def test_empty_room_has_no_periodic_fields(self):
        self.r.delta = 1
        for _ in range(30):
            self.r.map.reinforce([self.p, self.q])
        self.assertFalse(self.r.fields)

    def test_camera_and_solids(self):
        self.q.pos = 10 + 20j
        self.r.tick(0.1, {"0": -1j})
        self.assertLess(self.p.pos.imag, 8)
        self.assertLessEqual(self.r.top, self.p.pos.imag)
        self.assertGreater(self.r.top + self.r.view, self.q.pos.imag)
        self.p.pos = 10 + 8j
        self.g.crates.add(10 + 7j)
        self.g.walk(self.p, -2j)
        self.assertGreater(self.p.pos.imag, 7.7)
        self.g.floor.remove(11 + 8j)
        self.g.walk(self.p, 2)
        self.assertLess(self.p.pos.real, 10.2)

    def test_cost_and_unlocks(self):
        for kind, (debut, price, hp, _) in enc.BOSSES.items():
            with patch("random.random", return_value=0):
                for number, unlocked, expected in [
                    (debut, {kind}, False),
                    (debut + 1, set(), False),
                    (debut + 1, {kind}, True),
                ]:
                    group = enc.plan(price, number, "Balanced", unlocked)
                    self.assertEqual(any(s.kind == kind for s in group), expected)
            self.r.round = debut - 1
            self.r.next_round()
            self.r.map.open_room(self.r.map.last)
            boss = next(f for f in self.r.foes if f.boss)
            self.assertEqual(boss.kind, kind)
            self.assertNotIn(kind, self.r.defeated)
            boss.hp = 0
            self.r.tick(0.01, {})
            self.assertIn(kind, self.r.defeated)
        self.assertEqual(enc.Spawn("Bat", "Blue", "Champion+Armored").cost, 45000)
        e = self.foe("Bat", rarity="Blue", modifier="Champion+Armored")
        self.assertEqual((e.hp, e.drops), (500, 160))
        for n in (1, 5, 6, 10, 16, 30):
            random.seed(n)
            a = enc.plan(enc.threat(n), n, "Champion", self.r.defeated)
            random.seed(n)
            self.assertEqual(a, enc.plan(enc.threat(n), n, "Champion", self.r.defeated))
            self.assertEqual(sum(f.cost for f in a), enc.threat(n))
            for f in a:
                self.assertLessEqual(len(enc.modifiers(f.modifier)), 1 if n < 16 else 2)

    def test_telegraphs(self):
        r = self.r
        for kind, cast in [
            ("Bat", "Dive"),
            ("Spider", "Web"),
            ("Charger", "Rush"),
            ("Burrower", "Dig"),
            ("Wisp", "Orb"),
            ("Bombardier", "Lob"),
            ("Pack Howler", "Howl"),
        ]:
            r.foes.clear()
            e = self.foe(kind)
            r.update_enemy(e, 0.01)
            self.assertEqual(e.cast, cast)
            self.assertGreater(e.timer, 0.5)
            self.assertEqual(self.p.hp, 5)
            if kind == "Burrower":
                self.assertNotEqual(e.mark, self.p.pos)
                self.g.crates.add(e.mark)
                tactics.release(r, e)
                self.assertEqual(e.pos, 10 + 4j)
                self.g.crates.clear()
            elif kind == "Charger":
                tactics.release(r, e)
                self.g.floor.remove(10 + 5j)
                for _ in range(5):
                    r.update_enemy(e, 0.03)
                self.assertGreater(e.stun, 0)
                self.g.floor.add(10 + 5j)
            elif kind == "Pack Howler":
                tactics.hit(e, 1, self.p.pos)
                self.assertFalse(e.cast)
            elif kind == "Wisp":
                self.assertTrue(tactics.hit(e, 1, self.p.pos))
                tactics.release(r, e)
                self.assertFalse(tactics.hit(e, 1, self.p.pos))
            elif kind == "Bombardier":
                other = self.foe("Demon", self.p.pos + 1)
                tactics.release(r, e)
                tactics.fields(r, 0.01)
                self.assertLessEqual(other.hp, 0)
                self.assertEqual(self.p.hp, 4)
                self.p.hp = 5
        e = self.foe("Mimicling")
        r.update_enemy(e, 0.01)
        self.assertFalse(e.revealed)
        self.p.pos = e.pos + 1
        r.update_enemy(e, 0.01)
        self.assertEqual(e.cast, "Snap")

    def test_revive_and_direction(self):
        e = self.foe("Shield Skeleton")
        self.assertFalse(tactics.hit(e, 1, e.pos + 1j))
        self.assertTrue(tactics.hit(e, 1, e.pos - 1j))
        e.hp = 0
        self.r.tick(0.01, {})
        n = self.foe("Necromancer", 9 + 5j)
        self.r.update_enemy(n, 0.01)
        self.assertEqual(n.cast, "Revive")
        tactics.release(self.r, n)
        self.assertTrue(self.r.foes[-1].reborn)
        self.assertFalse(self.r.graves)
        armor = self.foe("Demon", modifier="Armored")
        tactics.hit(armor, 1, armor.pos + 1j)
        self.assertEqual(armor.hp, 0.75)

    def test_auras(self):
        r = self.r
        e = self.foe("Demon", modifier="Vampiric+Frost")
        e.hp = 0.9
        r.hurt(self.p, 1, e)
        self.assertEqual(e.hp, 1)
        tactics.aura(r, e, 0.1)
        self.assertEqual(r.fields[-1].kind, "Ice")
        e = self.foe("Spider", modifier="Windbound+Unstable")
        tactics.aura(r, e, 4)
        self.assertEqual(sum(f.kind == "Bolt" for f in r.fields), 3)
        pull = next(f for f in r.fields if f.kind == "Pull")
        self.p.pos = e.pos + 3j
        self.g.crates.add(e.pos + 1j)
        tactics.fields(r, pull.delay + 0.01)
        self.assertEqual(self.p.pos, e.pos + 3j)
        self.g.crates.clear()
        tactics.fields(r, 0.02)
        self.assertLess(self.p.pos.imag, 7)
        e = self.foe("Demon", self.q.pos + 1, modifier="Enraged")
        r.update_enemy(e, 0.02)
        self.assertEqual(e.cast, "Bash")
        tactics.release(r, e)
        self.assertEqual(r.fields[-1].kind, "Fire")

    def test_boss_sequences(self):
        for k, first in [
            ("Slime King", "Leap"),
            ("Bone Emperor", "Bones CW"),
            ("The Forgotten Knight", "Charge"),
            ("Dungeon Heart", "Vents"),
            ("The Abyss Lord", "Leap"),
        ]:
            self.r.foes.clear()
            e = self.foe(k, 9.5 + 4.5j, boss=True)
            e.hp = e.maxhp * 0.2
            self.r.update_enemy(e, 0.02)
            self.assertEqual(e.cast, first)
            self.assertGreater(e.phase, 1)
            if k == "The Abyss Lord":
                self.assertEqual(
                    e.combo,
                    [
                        "Bone fan",
                        "Charge",
                        "Vents",
                        "Bones CCW",
                        "Swing",
                        "Vents",
                        "Leap",
                    ],
                )
            tactics.release(self.r, e)
            if k == "Slime King":
                self.assertEqual(e.combo, ["Leap"] * 3 + ["Pulse"])
            if k == "Dungeon Heart":
                self.assertEqual(e.pos, 9.5 + 4.5j)
                self.assertLessEqual(len(self.r.fields), 11)

    def test_synergies(self):
        b = self.r
        self.assertEqual(len({o[0] for pool in forge.EXTRA.values() for o in pool}), 45)
        b.job = "Engineer"
        forge.begin(b, 15)
        b.bag.update(Coin=20, Bone=1)
        self.assertFalse(forge.eligible(b, "Cold coil"))
        b.ranks.update(Frostbite=1, Afterglow=1, Shock=1, Permafrost=1)
        self.assertTrue(forge.eligible(b, "Cold coil"))
        b.offers = [next(o for o in forge.EXTRA["Engineer"] if o[0] == "Cold coil")]
        self.assertTrue(b.buy(0))
        b.offers = [next(o for o in forge.EXTRA["Engineer"] if o[0] == "Cold coil")]
        self.assertFalse(b.buy(0))
        e = self.foe("Charger")
        f = self.foe("Demon", e.pos + 1)
        forge.bomb_hit(b, b, e, self.p.pos)
        self.assertEqual(e.slow, 3.5)
        self.assertEqual(f.hp, 0)
        e.slow = 0
        forge.action(b, self.p, 0.7, True)
        forge.devices(b, 0.01)
        self.assertEqual(e.slow, 2)

    def test_independent_combos(self):
        r = self.r
        p, q = self.p, self.q
        q.pos = p.pos + 2
        p.build.job = "Warden"
        p.build.ranks.update(Mending=1, Bastion=1)
        q.hp = 3
        forge.action(r, p, 0.02, True)
        self.assertEqual((q.hp, q.guard), (4.3, 3))
        r.hurt(q)
        self.assertEqual(q.hp, 4.3)
        q.build.job = "Alchemist"
        q.build.ranks.update(Catalyst=1)
        e = self.foe("Charger", q.pos + 1)
        forge.action(r, q, 0.02, True)
        self.assertEqual((e.hp, e.slow), (2, 3))
        forge.bomb_hit(r, q.build, e, q.pos)
        self.assertEqual(e.hp, 0)
        self.assertFalse(p.build.ranks["Catalyst"])
        p.build.ranks.update(Starburst=1, Pierce=1)
        self.g.crates.add(p.pos + 1)
        self.assertIn(p.pos + 2, r.blast(p.pos, 1, 0))
        self.assertIn(p.pos + 1 + 1j, r.blast(p.pos, 1, 0))
        self.assertNotIn(p.pos + 1 + 1j, r.blast(p.pos, 1, 1))

    def test_summon_reserve_and_walls(self):
        for number, add in [
            (5, "Demon"),
            (10, "Slime"),
            (15, "Skeleton"),
            (25, "Shield Skeleton"),
        ]:
            r = self.r
            r.round = number - 1
            r.next_round()
            r.map.open_room(r.map.last)
            room = r.map.rooms[r.map.last]
            boss = next(f for f in r.foes if f.boss)
            old = room.reserve
            self.assertTrue(r.summon(boss))
            summoned = [f for f in r.foes if f.rally is boss]
            self.assertTrue(all(f.kind == add and r.fits(f, f.pos) for f in summoned))
            self.assertEqual(old - room.reserve, len(summoned) * enc.BASE[add])
            self.assertLessEqual(sum(f.room == room.number for f in r.foes), room.cap)

    def test_secrets(self):
        for kind in ("Vault", "Treasury", "Shrine", "Trial", "Cache", "Archive"):
            with patch("vault.random.random", return_value=0.1):
                self.r.next_round()
            v = self.r.map.vault
            self.r.map.open_room(v.room)
            v.kind = kind
            v.mimic = False
            v.breach(v.door)
            self.p.pos = v.center - (1j if len(v.options()) == 2 else 0)
            self.r.foes.clear()
            v.tick([self.p], 0.01)
            if kind == "Trial":
                self.assertTrue(v.trial)
                self.assertTrue(all(e.pos not in v.inside for e in v.trial))
                v.tick([self.p], 16)
                self.assertFalse(self.r.foes)
            self.assertEqual(v.state, "empty")
            self.assertIn(v.door, self.g.floor)
        self.assertEqual(self.r.ranks["Amber"], 1)
