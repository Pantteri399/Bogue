import unittest
from types import SimpleNamespace

from bogue import direction


def pad(name, x, y, buttons=()):
    return SimpleNamespace(name=name, get_axis=(x, y).__getitem__,
                           get_button=buttons.__contains__)


class JoyConTests(unittest.TestCase):
    def test_drift_and_full_travel(self):
        for name in ("Nintendo Switch Joy-Con (L)", "JoyCon (R)", "Joy-Con (L/R)"):
            self.assertEqual(direction(pad(name, 6000, -5000)), 0)
            self.assertEqual(direction(pad(name, 0, -29000)), -1j)
            self.assertAlmostEqual(direction(pad(name, 18842, 0)).real, .5, places=4)

    def test_dpad_overrides_stick(self):
        self.assertEqual(direction(pad("Joy-Con (L/R)", -30000, 0, (14,))), 1)

    def test_other_controllers_keep_original_curve(self):
        self.assertAlmostEqual(direction(pad("Xbox", 8192, 0)).real, .0625)

    def test_default_split_and_optional_pairing(self):
        import os
        from unittest.mock import patch
        from bogue import configure_controllers

        combine = "SDL_JOYSTICK_HIDAPI_COMBINE_JOY_CONS"
        with patch.dict(os.environ, clear=True):
            configure_controllers()
            self.assertEqual(os.environ[combine], "0")
            self.assertEqual(os.environ["SDL_JOYSTICK_HIDAPI_VERTICAL_JOY_CONS"], "0")
            self.assertEqual(os.environ["SDL_GAMECONTROLLER_USE_BUTTON_LABELS"], "0")
            os.environ[combine] = "1"
            configure_controllers()
            self.assertEqual(os.environ[combine], "1")

    def test_three_independent_sticks(self):
        pads = [
            pad("PS4 Controller", 16384, 0),
            pad("Joy-Con (L)", 0, -30000),
            pad("Joy-Con (R)", -30000, 0),
        ]
        self.assertAlmostEqual(direction(pads[0]), 0.375)
        self.assertEqual([direction(p) for p in pads[1:]], [-1j, -1])
