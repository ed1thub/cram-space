from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.test import SimpleTestCase

from . import t19_demo


class WalkthroughClockTests(SimpleTestCase):
    def test_clock_keeps_the_fixture_day_and_rejects_rewinds(self):
        melbourne = ZoneInfo("Australia/Melbourne")
        start = datetime(2027, 1, 18, 9, 55, tzinfo=melbourne)

        with TemporaryDirectory() as directory, patch.object(
            t19_demo, "CLOCK_FILE", Path(directory) / "clock.txt",
        ):
            t19_demo.write_clock(start)
            for phase, minute in (("check-in", 5), ("release", 15), ("claim", 20)):
                t19_demo.advance_clock(phase)
                self.assertEqual(t19_demo.read_clock(), start.replace(hour=10, minute=minute))

            with self.assertRaisesRegex(ValueError, "fresh T-19 Compose project"):
                t19_demo.advance_clock("reserve")
            self.assertEqual(t19_demo.read_clock(), start.replace(hour=10, minute=20))
