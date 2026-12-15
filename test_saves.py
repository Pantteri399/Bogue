import random
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import bogue
import forge
import saves
from test_rogue import start


class SaveTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(random.setstate, random.getstate())
        random.seed(52)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        slot = patch.object(saves, "SLOT", Path(folder.name) / "game.json")
        slot.start()
        self.addCleanup(slot.stop)

    def reload(self, count):
        g = bogue.Game()
        g.rogue = True
        g.checkpoint = saves.load()
        g.level = g.checkpoint["difficulty"]
        g.start()
        self.assertEqual(g.mode, "Lobby")
        for i in range(count):
            g.action(f"Pad {i + 1}")
        g.start()
        return g

    def test_smaller_party(self):
        g = start(3)
        g.level = 2
        b = g.run
        b.round, b.job, b.level, b.xp = 6, "Knight", 5, 11
        b.blessings = ["Fleet"] * 5
        b.bag["Coin"] = 17
        b.ranks["Satchel"] = 1
        g.players[0].hp = 2.5
        saves.save(b)
        loaded = self.reload(1)
        self.assertEqual((loaded.mode, loaded.level), ("Playing", 2))
        self.assertEqual(len(loaded.players), 1)
        self.assertEqual(loaded.run.builds, [loaded.run])
        self.assertEqual(loaded.players[0].hp, 2.5)
        for key in (*saves.FIELDS, "bag", "ranks"):
            self.assertEqual(getattr(loaded.run, key), getattr(b, key))
        loaded.tick(.01, {})

    def test_late_join(self):
        g = start()
        g.run.round = 12
        g.run.job = "Scout"
        g.run.bag["Coin"] = 20
        saves.save(g.run)
        loaded = self.reload(4)
        self.assertEqual(loaded.mode, "Shop")
        for b in loaded.run.builds[1:]:
            self.assertEqual((b.level, b.xp, b.mastery), (1, 0, 2))
            self.assertFalse(b.bag)
            self.assertEqual(len(b.blessings), 10)
            self.assertLessEqual(b.blessings.count("Resolve"), 1)
            self.assertEqual(loaded.mode, "Shop")
            b.choice = list(forge.CLASSES).index("Demolitionist")
            forge.shop_command(loaded, b, "buy")
            self.assertEqual(b.ranks["Blast guard"], 1)
        self.assertEqual((loaded.mode, loaded.run.round), ("Playing", 12))
        self.assertEqual(loaded.run.job, "Scout")
        loaded.tick(.01, {})

    def test_class_boundary(self):
        for number in (1, 2, 3, 6):
            g = start()
            g.run.round = number
            saves.save(g.run)
            loaded = self.reload(2)
            b = loaded.run.builds[1]
            self.assertEqual(len(b.blessings), number - 1)
            self.assertEqual(b.mastery, min(2, number - 1))
            self.assertEqual(loaded.mode, "Shop" if number > 2 else "Playing")
            if number > 2:
                self.assertEqual(loaded.run.stage, "Class")

    def test_invalid_slot(self):
        saves.SLOT.write_text('{"version":1}')
        with self.assertRaises(ValueError):
            saves.load()
