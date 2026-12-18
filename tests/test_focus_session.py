from unittest import TestCase

from desktop_buddy.focus_session import FocusSession


class FocusSessionTests(TestCase):
    def setUp(self):
        self.now = 100.0
        self.session = FocusSession(clock=lambda: self.now)

    def test_default_custom_and_reset(self):
        session = self.session
        self.assertEqual(session.display, "25:00")
        session.set_duration(5)
        session.start()
        self.now += 2.1
        self.assertEqual(session.display, "04:58")
        session.reset()
        self.assertEqual(session.display, "05:00")
        self.assertEqual(session.state, "ready")

    def test_pause_resume_counts_only_active_time(self):
        session = self.session
        session.set_duration(1)
        session.start()
        self.now += 12.3
        self.assertFalse(session.pause())
        self.now += 100
        self.assertEqual(session.display, "00:48")
        session.start()
        self.now += 47.6
        self.assertEqual(session.display, "00:01")
        self.now += .2
        self.assertTrue(session.tick())
        self.assertEqual(session.state, "complete")
        self.assertEqual(session.display, "00:00")
        self.assertFalse(session.tick())
        session.start()
        self.assertEqual(session.display, "01:00")

    def test_invalid_duration_and_change_during_session(self):
        for minutes in (0, 181, 1.5):
            with self.assertRaises(ValueError):
                self.session.set_duration(minutes)
        self.session.start()
        self.session.set_duration(10)
        self.assertEqual(self.session.duration, 1500)
