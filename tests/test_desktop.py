from random import Random
from unittest import TestCase

from desktop_buddy.behaviors import WINDOW_HEIGHT, WINDOW_WIDTH
from desktop_buddy.desktop import Area, Desktop


class CrossingRandom(Random):
    def random(self):
        return 0.0


class DesktopTests(TestCase):
    def test_work_area_uses_negative_origin_and_window_size(self):
        work_area = Area(-1280, 40, 1280, 720)
        self.assertEqual(work_area.fit((-2000, 0)), (-1280, 40))
        self.assertEqual(work_area.fit((0, 720)), (-WINDOW_WIDTH, 760 - WINDOW_HEIGHT))

    def test_crosses_a_continuous_horizontal_seam(self):
        desktop = Desktop([Area(-800, 0, 800, 600), Area(0, 0, 900, 600)])
        self.assertEqual(desktop.destination((-200, 150), 250, CrossingRandom(2)), (0, 150))
        self.assertEqual(desktop.destination((20, 150), 250, CrossingRandom(2)), (-156, 150))

    def test_crosses_a_continuous_vertical_seam(self):
        desktop = Desktop([Area(0, 0, 800, 600), Area(0, 600, 800, 700)])
        self.assertEqual(desktop.destination((320, 400), 250, CrossingRandom(2)), (320, 600))

    def test_refuses_gaps_and_partial_overlap(self):
        source = Area(0, 0, 800, 600)
        for target in (Area(801, 0, 800, 600), Area(800, 250, 800, 600)):
            rng = CrossingRandom(3)
            desktop = Desktop([source, target])
            for _ in range(25):
                end = desktop.destination((605, 150), 250, rng)
                self.assertEqual(source.fit(end), end)

    def test_random_roaming_never_leaves_the_work_area_or_stalls_at_a_corner(self):
        source = Area(-800, 40, 800, 560)
        desktop = Desktop([source])
        rng = Random(49)
        start = source.fit((0, 700))
        for _ in range(500):
            end = desktop.destination(start, rng.randint(65, 380), rng)
            self.assertEqual(source.fit(end), end)
            self.assertNotEqual(start, end)
            start = end

    def test_jump_respects_headroom_and_redirects_at_an_edge(self):
        area = Area(200, 40, 800, 600)
        desktop = Desktop([area])
        start = area.fit((1000, 47))
        end, lift = desktop.jump(start, 1, Random(6))
        self.assertLess(end[0], start[0])
        self.assertEqual(end[1], start[1])
        self.assertEqual(lift, 7)
        self.assertEqual(area.fit((end[0], end[1] - lift)), (end[0], end[1] - lift))
