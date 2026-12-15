import random
import unittest

import pygame as pg
import character
import forge
import simulator


class LabTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(random.setstate, random.getstate())
        random.seed(88)

    def test_routes(self):
        for number in range(1, 31):
            m = simulator.generate(number, number % 4)
            self.assertIn(len(m.rooms), range(12, 21))
            self.assertGreaterEqual(sum(d.side for d in m.doors), 2)
            self.assertEqual(m.rooms[m.last].bounds.top, 1)
            self.assertTrue(simulator.overview(m).get_height() <= 610)
            m.keys = 1
            for wing in (0, -1):
                m.order = []
                floor = set()
                for layer in sorted({room.layer for room in m.rooms.values()}):
                    group = [room for room in m.rooms.values() if room.layer == layer]
                    chosen = group[wing]
                    if layer:
                        door = next(d for d in m.doors if d.targets == (chosen.number,)
                                    and d.tiles[0] - d.direction in floor)
                        self.assertTrue(m.ready(door))
                        self.assertIn(door.tiles[0] + door.direction, chosen.floor)
                        floor.update(door.tiles)
                    floor.update(chosen.floor)
                    m.order.append(chosen.number)
                self.assertTrue(m.ready(m.exit))
                queue = [m.gate - 1j]
                seen = set(queue)
                for z in queue:
                    for d in (1, -1, 1j, -1j):
                        if z+d in floor and z+d not in seen:
                            seen.add(z+d)
                            queue.append(z+d)
                self.assertIn(m.exit.tiles[0] + 1j, seen)

    def test_build_and_stock(self):
        lab = simulator.Lab()
        lab.shop = True
        b = lab.build
        pg.font.init()
        screen = pg.Surface((1080, 720))
        for job in forge.CLASSES:
            lab.job = simulator.JOBS.index(job)
            lab.roll()
            for name, _, cap, _ in forge.EXTRA[job]:
                lab.rank(name, cap, cap)
                self.assertNotIn(name, [o[0] for o in b.offers])
            lab.draw(screen)
            lab.reset()
        lab.job = simulator.JOBS.index("Scout")
        lab.rank("Heavy throw", 1, 1)
        self.assertEqual(dict(character.attacks(None, b))["Dash throw"], 2)
        lab.change("job", 1, 0, len(forge.CLASSES)-1)
        self.assertFalse(b.ranks["Heavy throw"])
        lab.rank("Echo", 1, 1)
        self.assertEqual(dict(character.attacks(None, b))["Bomb"], 1.5)
