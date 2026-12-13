import unittest
from unittest.mock import patch

import pygame as pg

import attire
import bogue
import character
import forge
from test_rogue import start


class CharacterTests(unittest.TestCase):
    def test_equipment_changes_every_rank(self):
        b = start().run
        canvas = pg.Surface((100, 100))

        def render():
            canvas.fill("black")
            bogue.robot(canvas, 50, 50, 0, 1, build=b)
            return pg.image.tobytes(canvas, "RGB")

        with patch("pygame.time.get_ticks", return_value=430):
            for job in forge.CLASSES:
                b.job = job
                pool = forge.BASE + forge.EXTRA[job]
                for full in (False, True):
                    b.ranks.clear()
                    b.holy = full
                    b.blessings = set(list(forge.BLESSINGS)[:4]) if full else set()
                    if full:
                        for name, _, cap, _ in pool:
                            b.ranks[name] = cap
                    for name, _, cap, _ in pool:
                        for rank in range(cap):
                            b.ranks[name] = rank
                            previous = render()
                            b.ranks[name] += 1
                            self.assertTrue(
                                previous != render(), (job, name, rank, full)
                            )
                        b.ranks[name] = cap if full else 0

    def test_sheet_is_personal_and_read_only(self):
        self.assertEqual(set(attire.BLESSING_COLORS), set(forge.BLESSINGS))
        g = start(4)
        g.mode = "Shop"
        for b in g.run.builds:
            forge.begin(b, 1)
        b = g.run.builds[3]
        b.job = "Scout"
        b.holy = True
        b.blessings.add("Fleet")
        b.ranks.update({"Dash charge": 2, "Amber": 3})
        before = list(b.offers)
        seat = forge.sheet_seat(g, (950, 380))
        self.assertEqual(seat, g.seats[3])
        character.show(g, seat)
        self.assertEqual(g.sheet_player, 3)
        rows = {name: rank for _, name, rank, _ in character.inventory(g.run, b)}
        self.assertEqual(rows["Dash charge"], "2/2")
        self.assertEqual(rows["Amber"], "x3")
        self.assertIn("Fleet", rows)
        self.assertIn("Sacred Crucifix", rows)
        character.move(g, step=-1)
        self.assertEqual(g.sheet_index, len(rows) - 1)
        character.move(g, side=1)
        self.assertEqual((g.sheet_player, g.sheet_index), (0, 0))
        character.event(g, pg.event.Event(pg.CONTROLLERBUTTONDOWN, button=1))
        self.assertEqual(g.mode, "Shop")
        self.assertEqual(b.offers, before)
        self.assertFalse(b.ready)

    def test_pause_and_page_navigation(self):
        self.assertNotIn("My Character", bogue.pause_options(bogue.Game()))
        g = start()
        g.mode = "Paused"
        self.assertIn("My Character", bogue.pause_options(g))
        g.run.job = "Knight"
        for name, _, cap, _ in forge.BASE:
            g.run.ranks[name] = cap
        character.show(g)
        pg.font.init()
        screen = pg.Surface((1280, 720))
        for _ in range(character.ROWS):
            character.event(g, pg.event.Event(pg.KEYDOWN, key=pg.K_DOWN))
        bogue.draw(screen, g, {})
        self.assertEqual(g.sheet_index, character.ROWS)
        character.event(g, pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE))
        self.assertEqual(g.mode, "Paused")
