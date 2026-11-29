import threading
import unittest
from unittest.mock import patch

from wordclock_tools.wordclock_colors import Color
from wordclock_tools.wordclock_display import wordclock_display
from wordclock_tools.wordclock_screen import wordclock_screen


class Buffer:
    def __init__(self):
        self.frames = []

    def show_rgb_frame(self, frame):
        self.frames.append(bytes(frame))


class RendererTests(unittest.TestCase):
    def setUp(self):
        display = self.display = object.__new__(wordclock_display)
        display.wcl = type('Layout', (), {'WCA_WIDTH': 2, 'WCA_HEIGHT': 1, 'LED_COUNT': 6})()
        display.mutex = threading.Lock()
        display.strip = Buffer()
        display.fps = 30
        display.setBrightness(17)
        display.transition_cache_next = wordclock_screen(display)
        display.transition_cache_curr = wordclock_screen(display)

    def test_fade_matches_target_and_preserves_pending_colors(self):
        d = self.display
        color = Color(255, 255, 255)
        d.setColorBy2DCoordinates(0, 0, color)
        d.setColorByMinute(3, color)
        with patch('wordclock_tools.wordclock_display.sleep'):
            d.show('fadeOutIn', 5)
        self.assertEqual([f[0] for f in d.strip.frames], [0, 0, 0, 0, 5, 10, 15, 17])
        self.assertEqual(d.strip.frames[-1], bytes([17]*3 + [0]*12 + [17]*3))
        self.assertEqual(d.getBrightness(), 17)
        color.r = 0
        self.assertEqual(d.transition_cache_curr.matrix[0][0].r, 255)

    def test_new_brightness_takes_over_during_fade(self):
        d = self.display
        d.setColorBy2DCoordinates(0, 0, Color(255, 0, 0))
        def change_brightness(_):
            self.assertFalse(d.mutex.locked())
            d.setBrightnessAndShow(7)
        with patch('wordclock_tools.wordclock_display.sleep', side_effect=change_brightness):
            d.show('fadeOutIn', 5)
        self.assertEqual(len(d.strip.frames), 2)
        self.assertEqual(d.strip.frames[-1][0], 7)
        self.assertEqual(d.getBrightness(), 7)
