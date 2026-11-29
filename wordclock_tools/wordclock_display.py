import configparser
import fontdemo
import logging
import math
import os
from copy import deepcopy
from functools import lru_cache
from PIL import Image
from . import wiring
from time import monotonic, sleep
from threading import Lock
import wordclock_plugins.time_default.time_bavarian as time_bavarian
import wordclock_plugins.time_default.time_dutch as time_dutch
import wordclock_plugins.time_default.time_english as time_english
import wordclock_plugins.time_default.time_french as time_french
import wordclock_plugins.time_default.time_german as time_german
import wordclock_plugins.time_default.time_german2 as time_german2
import wordclock_plugins.time_default.time_italian as time_italian
import wordclock_plugins.time_default.time_romanian as time_romanian
import wordclock_plugins.time_default.time_dutch as time_dutch
import wordclock_plugins.time_default.time_swabian as time_swabian
import wordclock_plugins.time_default.time_swabian2 as time_swabian2
import wordclock_plugins.time_default.time_swiss_german as time_swiss_german
import wordclock_plugins.time_default.time_swiss_german2 as time_swiss_german2
import wordclock_plugins.time_default.time_swedish as time_swedish
import wordclock_tools.wordclock_colors as wcc
import wordclock_tools.wordclock_screen as wordclock_screen


@lru_cache(maxsize=16)
def _brightness_levels(brightness):
    return bytes(channel * brightness // 255 for channel in range(256))


class wordclock_display:
    """
    Class to display any content on the wordclock display
    Depends on the (individual) wordclock layout/wiring
    """

    def __init__(self, config, wci):
        """
        Initialization
        """
        # Get the wordclocks wiring-layout
        self.wcl = wiring.wiring(config)
        self.wci = wci

        self.transition_cache_next = wordclock_screen.wordclock_screen(self)
        self.transition_cache_curr = wordclock_screen.wordclock_screen(self)

        self.config = config
        self.base_path = config.get('wordclock', 'base_path')
        self.mutex = Lock()
        self._animation = None

        self.setBrightness(config.getint('wordclock_display', 'brightness'))

        if config.getboolean('wordclock', 'developer_mode'):
            import wordclock_tools.wordclock_strip_wx as wcs_wx
            self.strip = wcs_wx.WxStrip(wci)
        else:
            import wordclock_tools.wordclock_strip_neopixel as wcs_neo
            self.strip = wcs_neo.wordclock_strip_neopixel(self.wcl)

        if config.get('wordclock_display', 'default_font') == 'wcfont':
            self.default_font =  self.base_path + '/wcfont.ttf'
        else:
            self.default_font = os.path.join('/usr/share/fonts/truetype/freefont/', config.get('wordclock_display', 'default_font') + '.ttf')

        self.strip.begin()

        # Choose default fgcolor
        fgcolor = ''.join(config.get('plugin_time_default', 'default_fg_color'))

        if fgcolor == 'BLACK':
            self.default_fg_color = wcc.BLACK
        elif fgcolor == 'WHITE':
            self.default_fg_color = wcc.WHITE
        elif fgcolor == 'WWHITE':
            self.default_fg_color = wcc.WWHITE
        elif fgcolor == 'RED':
            self.default_fg_color = wcc.RED
        elif fgcolor == 'YELLOW':
            self.default_fg_color = wcc.YELLOW
        elif fgcolor == 'LIME':
            self.default_fg_color = wcc.LIME
        elif fgcolor == 'GREEN':
            self.default_fg_color = wcc.GREEN
        elif fgcolor == 'BLUE':
            self.default_fg_color = wcc.BLUE
        else:
            print('Could not detect default_fg_color: ' + fgcolor + '.')
            print('Choosing default: warm white')
            self.default_fg_color = wcc.WWHITE

        # Choose default bgcolor
        bgcolor = ''.join(config.get('plugin_time_default', 'default_bg_color'))

        if bgcolor == 'BLACK':
            self.default_bg_color = wcc.BLACK
        elif bgcolor == 'WHITE':
            self.default_bg_color = wcc.WHITE
        elif bgcolor == 'WWHITE':
            self.default_bg_color = wcc.WWHITE
        elif bgcolor == 'RED':
            self.default_bg_color = wcc.RED
        elif bgcolor == 'YELLOW':
            self.default_bg_color = wcc.YELLOW
        elif bgcolor == 'LIME':
            self.default_bg_color = wcc.LIME
        elif bgcolor == 'GREEN':
            self.default_bg_color = wcc.GREEN
        elif bgcolor == 'BLUE':
            self.default_bg_color = wcc.BLUE
        else:
            print('Could not detect default_bg_color: ' + bgcolor + '.')
            print('Choosing default: black')
            self.default_bg_color = wcc.BLACK

        # For backward compatibility
        language = ''.join(config.get('wordclock_display', 'language'))
        logging.info('Setting language to ' + language + '.')
        if language == 'bavarian':
            self.taw = time_bavarian.time_bavarian()
        elif language == 'dutch':
            self.taw = time_dutch.time_dutch()
        elif language == 'english':
            self.taw = time_english.time_english()
        elif language == 'french':
            self.taw = time_french.time_french()
        elif language == 'german':
            self.taw = time_german.time_german()
        elif language == 'german2':
            self.taw = time_german2.time_german2()
        elif language == 'italian':
            self.taw = time_italian.time_italian()
        elif language == 'romanian':
            self.taw = time_romanian.time_romanian()
        elif language == 'swabian':
            self.taw = time_swabian.time_swabian()
        elif language == 'swabian2':
            self.taw = time_swabian2.time_swabian2()
        elif language == 'swedish':
            self.taw = time_swedish.time_swedish()
        elif language == 'swiss_german':
            self.taw = time_swiss_german.time_swiss_german()
        elif language == 'swiss_german2':
            self.taw = time_swiss_german2.time_swiss_german2()
        else:
            logging.error('Could not detect language: ' + language + '.')
            logging.info('Choosing default: german')
            self.taw = time_german.time_german()

        self.fps = self.config.getint('wordclock', 'animation_fps')


    def getBrightness(self):
        """
        Returns the current brightness of the wordclock display
        """
        return self.brightness

    def setBrightness(self, brightness):
        """
        Sets the provided brightness to the wordclock display
        """
        self.brightness = int(max(min(brightness, 255), 0))

    def setBrightnessAndShow(self, brightness):
        """
        Sets the provided brightness to the wordclock display
        """
        with self.mutex:
            self.setBrightness(brightness)
            self._show_next()

    def setColorBy1DCoordinates(self, ledCoordinates, color):
        """
        Sets a pixel at given 1D coordinates
        """
        for i in ledCoordinates:
            self.setColorBy2DCoordinates(i % self.get_wca_width(), i // self.get_wca_width(), color)

    def setColorBy2DCoordinates(self, x, y, color):
        """
        Sets a pixel at given 2D coordinates
        """
        self.transition_cache_next.matrix[x][y] = color

    def setColorByMinute(self, min, color):
        if min >= 0 and min < 4:
            self.transition_cache_next.minutes[min] = color

    def get_wca_height(self):
        """
        Returns the height of the WCA
        """
        return self.wcl.WCA_HEIGHT

    def get_wca_width(self):
        """
        Returns the width of the WCA
        """
        return self.wcl.WCA_WIDTH

    def get_led_count(self):
        """
        Returns the overall number of LEDs
        """
        return self.wcl.LED_COUNT

    def dispRes(self):
        """
        Returns the resolution of the wordclock array as string
        E.g. to choose the correct resolution of animations and icons
        """
        return str(self.wcl.WCA_WIDTH) + 'x' + str(self.wcl.WCA_HEIGHT)

    def setColorToAll(self, color, includeMinutes=True):
        """
        Sets a given color to all leds
        If includeMinutes is set to True, color will also be applied to the minute-leds.
        """
        for x in range(self.get_wca_width()):
            for y in range(self.get_wca_height()):
                self.transition_cache_next.matrix[x][y] = color
        if includeMinutes:
            for m in range(4):
                self.transition_cache_next.minutes[m] = color

    def setColorTemperatureToAll(self, temperature, includeMinutes=True):
        """
        Sets a color to all leds based on the provided temperature in Kelvin
        If includeMinutes is set to True, color will also be applied to the minute-leds.
        """
        self.setColorToAll(wcc.color_temperature_to_rgb(temperature), includeMinutes)

    def resetDisplay(self):
        """
        Reset display
        """
        self.setColorToAll(wcc.BLACK, True)

    def showIcon(self, plugin, iconName):
        """
        Dispays an icon with a specified name.
        The icon needs to be provided within the graphics/icons folder.
        """
        self.setImage(
            self.base_path + '/wordclock_plugins/' + plugin + '/icons/' + self.dispRes() + '/' + iconName + '.png')

    def setImage(self, absPathToImage):
        """
        Set image (provided as absolute path) to current display
        """
        with Image.open(absPathToImage) as img:
            rgb = img.convert('RGB')
            pixels = rgb.load()
            for x in range(rgb.width):
                for y in range(rgb.height):
                    self.setColorBy2DCoordinates(x, y, wcc.Color(*pixels[x, y]))
        self.show()

    def animate(self, plugin, animationName, fps=10, count=1, invert=False):
        """
        Runs an animation
        plugin: Plugin-name
        num_of_frames: Number of frames to be displayed
        count: Number of runs
        fps: frames per second
        invert: Invert order of animation
        """
        animation_dir = self.base_path + '/wordclock_plugins/' + plugin + '/animations/' + self.dispRes() + '/' + animationName + '/'
        num_of_frames = len([file_count for file_count in os.listdir(animation_dir)])

        if invert:
            animation_range = list(range(num_of_frames - 1, -1, -1))
        else:
            animation_range = list(range(0, num_of_frames))

        for _ in range(count):
            for i in animation_range:
                self.setImage(animation_dir + str(i).zfill(3) + '.png')
                if self.wci.waitForExit(1.0 / fps):
                    return

    def showText(self, text, font=None, fg_color=None, bg_color=None, fps=10, count=1):
        """
        Display text on display
        """
        if font is None:
            font = self.default_font
        if fg_color is None:
            fg_color = self.default_fg_color
        if bg_color is None:
            bg_color = self.default_bg_color

        text = '    ' + text + '    '

        fnt = fontdemo.Font(font, self.wcl.WCA_HEIGHT)

        text_as_pixel = fnt.render_text(text)
        text_width, text_height = text_as_pixel.width, text_as_pixel.height
        width, height = self.get_wca_width(), self.get_wca_height()
        foreground = (fg_color.r, fg_color.g, fg_color.b)
        background = (bg_color.r, bg_color.g, bg_color.b)
        steps = max(1, math.ceil(30 / fps))
        palette = [bytes((bg * (steps - step) + fg * step) // steps
                         for bg, fg in zip(background, foreground))
                   for step in range(steps + 1)]
        frame = bytearray(bytes(background) * (width * height + 4))

        def draw(offset, fraction):
            for y in range(min(text_height, height)):
                for x in range(width):
                    column = x + offset
                    first = column < text_width and text_as_pixel.pixels[y * text_width + column]
                    second = column + 1 < text_width and text_as_pixel.pixels[y * text_width + column + 1]
                    level = (steps - fraction if first else 0) + (fraction if second else 0)
                    index = (y * width + x) * 3
                    frame[index:index + 3] = palette[level]
            self.show_rgb_frame(frame)

        # Display text count times
        for _ in range(count):
            # Show first frame for 0.5 seconds
            draw(0, 0)
            if self.wci.waitForExit(0.5):
                return

            # Retain the requested character speed while interpolating between columns.
            deadline = monotonic()
            started = deadline
            frame_period = 1.0 / (fps * steps)
            total_steps = max(0, text_width - width + 1) * steps
            for step in range(total_steps):
                offset, fraction = divmod(step, steps)
                draw(offset, fraction)
                now = monotonic()
                deadline = max(deadline + frame_period, now)
                if self.wci.waitForExit(deadline - now):
                    return
            elapsed = monotonic() - started
            if total_steps and elapsed:
                logging.info('Scrolling text: %d frames in %.2f s (%.2f fps)',
                             total_steps, elapsed, total_steps / elapsed)

    def setMinutes(self, time, color):
        if time.minute % 5 != 0:
            for i in range(0, time.minute % 5):
                self.transition_cache_next.minutes[i] = color

    def apply_brightness(self, color):
        levels = _brightness_levels(self.getBrightness())
        return wcc.Color(levels[color.r], levels[color.g], levels[color.b])

    def _write_rgb_frame(self, frame, brightness):
        """Called with the display lock held. Scale once, then use the active strip."""
        if brightness != 255:
            frame = bytes(frame).translate(_brightness_levels(brightness))
        if hasattr(type(self.strip), 'show_rgb_frame'):
            self.strip.show_rgb_frame(frame)
            return

        channels = iter(frame)
        for y in range(self.get_wca_height()):
            for x in range(self.get_wca_width()):
                color = wcc.Color(next(channels), next(channels), next(channels))
                self.wcl.setColorBy2DCoordinates(self.strip, x, y, color)
        for minute in range(1, 5):
            color = wcc.Color(next(channels), next(channels), next(channels))
            self.wcl.setColorToMinute(self.strip, minute, color)
        self.strip.show()

    def render_transition_step(self, screen, scale_color=None):
        with self.mutex:
            if scale_color is None:
                self._write_rgb_frame(screen.rgb_frame(), self.brightness)
            else:
                for x, column in enumerate(screen.matrix):
                    for y, color in enumerate(column):
                        self.wcl.setColorBy2DCoordinates(self.strip, x, y, scale_color(color))
                for minute, color in enumerate(screen.minutes, 1):
                    self.wcl.setColorToMinute(self.strip, minute, scale_color(color))
                self.strip.show()

    def show_rgb_frame(self, frame):
        """Show row-major RGB bytes followed by the four minute pixels."""
        if len(frame) != (self.get_wca_width() * self.get_wca_height() + 4) * 3:
            raise ValueError('Unexpected RGB frame size')
        with self.mutex:
            self._animation = None
            screen = self.transition_cache_next
            screen.load_rgb_frame(frame)
            current = self.transition_cache_curr
            current.matrix = [column.copy() for column in screen.matrix]
            current.minutes = screen.minutes.copy()
            current.misc = screen.misc.copy()
            self._write_rgb_frame(frame, self.brightness)

    def _snapshot_next(self):
        screen = self.transition_cache_next
        frame = screen.rgb_frame()
        self.transition_cache_curr.load_rgb_frame(frame)
        self.transition_cache_curr.misc = deepcopy(screen.misc)
        return frame

    def _show_next(self):
        self._animation = None
        self._write_rgb_frame(self._snapshot_next(), self.brightness)

    def show(self, animation=None, animation_speed=5):
        with self.mutex:
            if self.fps <= 0 or animation_speed <= 0 or animation not in ('typewriter', 'fadeOutIn'):
                self._show_next()
                return

            token = self._animation = object()
            brightness = self.brightness
            previous = self.transition_cache_curr.rgb_frame()
            target = self._snapshot_next()
            if animation == 'typewriter':
                width = self.get_wca_width()
                offsets = [3 * (y * width + x)
                           for y in range(self.get_wca_height()) for x in range(width)
                           if self.transition_cache_next.matrix[x][y] is not wcc.BLACK]

        # A concurrent brightness change or a newer frame supersedes this animation.
        if animation == 'typewriter':
            partial = bytearray(len(target))
            for offset in offsets:
                partial[offset:offset + 3] = target[offset:offset + 3]
                with self.mutex:
                    if self._animation is not token:
                        return
                    self._write_rgb_frame(partial, brightness)
                sleep(1.0 / animation_speed)
        else:
            deadline = monotonic()
            fade_steps = math.ceil(brightness / animation_speed)
            for step in range(1, 2 * fade_steps):
                if step <= fade_steps:
                    frame = previous
                    level = max(0, brightness - step * animation_speed)
                else:
                    frame = target
                    level = (step - fade_steps) * animation_speed
                with self.mutex:
                    if self._animation is not token:
                        return
                    self._write_rgb_frame(frame, level)
                deadline += 1.0 / self.fps
                sleep(max(0, deadline - monotonic()))

        with self.mutex:
            if self._animation is token:
                self._write_rgb_frame(target, brightness)
                self._animation = None
