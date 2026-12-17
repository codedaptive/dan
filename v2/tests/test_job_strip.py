# codechi:test rit
"""job_strip (work order teamslot, decision 7): the BUILDS box's one cell per job. Unit tests: the pure function
only."""
import unittest

from dan.deck.render.job_strip import job_strip


class JobStripTests(unittest.TestCase):
    def test_one_cell_per_job_running_then_queued(self):
        for running, queued, motion, strip in ((2, 3, False, [("██", "green"), ("███", "faint")]),
                                               (1, 0, True, [("█", "green ~sweep"), ("", "faint")]),
                                               (0, 2, True, [("", "green"), ("██", "faint")])):
            with self.subTest(running=running, queued=queued, motion=motion):
                self.assertEqual(job_strip(running, queued, motion), strip)
