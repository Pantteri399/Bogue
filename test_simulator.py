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
            graph = {i: set() for i in m.rooms}
            for door in m.doors[:-1]:
                a, b = door.targets
                graph[a].add(b)
                graph[b].add(a)
                for z in door.tiles:
                    self.assertIn(z-door.direction, m.rooms[a].floor)
                    self.assertIn(z+door.direction, m.rooms[b].floor)
            distance = {1: 0}
            queue = [1]
            for i in queue:
                for j in graph[i]:
                    if j not in distance:
                        distance[j] = distance[i]+1
                        queue.append(j)
            self.assertEqual(len(distance), len(m.rooms))
            self.assertEqual(distance[m.last], m.shortest)
            self.assertIn(m.shortest, range(4, 10))
            self.assertEqual(len(graph[m.last]), 1)
            self.assertGreaterEqual(len(m.doors)-1, len(graph))
            self.assertTrue(all(room.bounds.w == 21 for room in m.rooms.values()))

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
