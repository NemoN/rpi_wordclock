import datetime
import os
from .time_seconds import time_seconds
import wordclock_tools.wordclock_colors as wcc


class plugin:
    """
    Drink mate and do some yoga while watching the time being over and over the same again.
    'The definition of insanity is doing the same thing over and over and expecting different results.' - Albert Einstein
    Credits: plotaBot
    """

    def __init__(self, config):
        """
        Initializations for the startup of the current wordclock plugin
        """
        # Get plugin name (according to the folder, it is contained in)
        self.name = os.path.dirname(__file__).split('/')[-1]
        self.pretty_name = "Seconds"
        self.description = "Shows the current seconds. The fool thinks no time flies;)"

        self.taw = time_seconds()

        self.bg_color = wcc.BLACK  # default background color
        self.word_color = wcc.WHITE  # default word color
        self.minute_color = wcc.BLACK  # default minute color

    def run(self, wcd, wci):
        """
        Displays time until aborted by user interaction on pin button_return
        """
        previous_second = None
        last_level = None
        while True:
            now = datetime.datetime.now()
            if now.second != previous_second:
                current = self.taw.get_time(now.second)
                fading = set(self.taw.get_time((now.second - 1) % 60)).difference(current)
                wcd.setColorToAll(self.bg_color, includeMinutes=True)
                wcd.setColorBy1DCoordinates(current, self.word_color)
                previous_second = now.second
                last_level = None

            # Fade the previous digits in twelve 50 ms steps, anchored to wall time.
            step = now.microsecond // 50000
            level = max(0, 110 - 10 * step)
            if level != last_level:
                wcd.setColorBy1DCoordinates(fading, wcc.Color(level, level, level))
                wcd.show()
                last_level = level

            delay = (step + 1) * 50000 if level else 1000000
            deadline = now.replace(microsecond=0) + datetime.timedelta(microseconds=delay)
            timeout = max(0, (deadline - datetime.datetime.now()).total_seconds())
            if wci.waitForEvent(timeout) in (wci.EVENT_BUTTON_RETURN, wci.EVENT_EXIT_PLUGIN,
                                              wci.EVENT_NEXT_PLUGIN_REQUESTED):
                return
