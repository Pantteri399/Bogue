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
            self.assertEqual(len(m.doors)-1, len(graph)-1)
            path = {m.last}
            current = m.last
            while current != 1:
                current = min(graph[current], key=distance.get)
                path.add(current)
            leaves = {i for i in graph if len(graph[i]) == 1 and i not in path}
            self.assertEqual(leaves, m.ends)
            for leaf in leaves:
                i = leaf
                while i not in path:
                    self.assertLessEqual(len(graph[i]), 2)
                    i = min(graph[i], key=distance.get)
                self.assertIn(distance[leaf]-distance[i], range(1, 5))
            self.assertIn(len(m.vaults), range(1, 4))
            self.assertEqual(len({v.room for v in m.vaults}), len(m.vaults))
            for v in m.vaults:
                self.assertNotEqual(v.room, m.last)
                self.assertIn(v.door+1, m.rooms[v.room].floor)
                self.assertNotIn(v.door, m.rooms[v.room].floor)
                self.assertFalse(v.inside & m.rooms[v.room].floor)
            for room in m.rooms.values():
                if room.hall:
                    continue
                floor = room.floor-room.boxes
                queue = [complex(*room.bounds.center)]
                seen = set(queue)
                for z in queue:
                    for d in (1, -1, 1j, -1j):
                        if z+d in floor and z+d not in seen:
                            seen.add(z+d)
                            queue.append(z+d)
                self.assertTrue(room.thresholds <= seen)
                for v in m.vaults:
                    if v.room == room.number:
                        self.assertIn(v.door+1, seen)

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
