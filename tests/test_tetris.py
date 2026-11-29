import unittest
from unittest.mock import Mock, patch

from wordclock_interfaces.event_handler import event_handler as Events
from wordclock_plugins.tetris.plugin import plugin as Tetris


class ManualTetrisTests(unittest.TestCase):
    def play(self, piece_index, actions, width=7, height=6):
        """Collect the displayed frames and frame count at each input wait."""
        game = Tetris(None)
        display = Mock()
        display.get_wca_width.return_value = width
        display.get_wca_height.return_value = height
        frames = []

        def show():
            frames.append({(x, y) for y, row in enumerate(game.field)
                           for x, cell in enumerate(row) if cell is not None})

        display.show.side_effect = show
        events = Events()
        inputs = iter([*actions, Events.EVENT_EXIT_PLUGIN])
        now = 0
        counts = []

        def wait(timeout):
            nonlocal now
            counts.append(len(frames))
            event = next(inputs)
            if event == Events.EVENT_INVALID:
                now += timeout
            return event

        events.waitForEvent = wait
        module = 'wordclock_plugins.tetris.plugin'
        with patch(module + '.time.monotonic', side_effect=lambda: now), \
             patch(module + '.random.choice', return_value=game.bricks[piece_index]), \
             patch(module + '.random.randint', return_value=0):
            game.run(display, events)
        return counts, frames

    def test_wall_and_square_rotation_skip_redraw_but_gravity_still_draws(self):
        left, right = Events.EVENT_BUTTON_LEFT, Events.EVENT_BUTTON_RIGHT
        counts, frames = self.play(3, [
            left, left, Events.EVENT_BUTTON_RETURN, Events.EVENT_INVALID,
            right, right, right,
        ], width=4)
        self.assertEqual(counts, [1, 2, 2, 2, 3, 4, 5, 5])
        self.assertEqual(frames[1], {(0, 0), (1, 0)})
        self.assertEqual(frames[2], {(0, 0), (1, 0), (0, 1), (1, 1)})

    def test_rotation_blocked_by_settled_piece_then_valid_move(self):
        # Land a horizontal I on the bottom row. The next I can still move
        # sideways two rows above it, but all three rotation attempts collide.
        counts, frames = self.play(0, [Events.EVENT_INVALID] * 9 + [
            Events.EVENT_BUTTON_RETURN, Events.EVENT_BUTTON_LEFT,
        ])
        before, after_rotation, after_move = counts[-3:]
        self.assertEqual(after_rotation, before)
        self.assertEqual(after_move, before + 1)
        self.assertEqual(frames[-1], {(x, 5) for x in range(1, 5)}
                         | {(x, 3) for x in range(4)})

    def test_valid_rotation_draws_new_orientation(self):
        counts, frames = self.play(0, [Events.EVENT_BUTTON_RETURN])
        self.assertEqual(counts, [1, 2])
        self.assertEqual(frames[-1], {(3, 0), (3, 1), (3, 2)})
