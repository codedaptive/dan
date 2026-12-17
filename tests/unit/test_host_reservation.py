# codechi:test zit
from time import gmtime
"""Validation reservation expiry, ownership and corrupt state."""
import json
import unittest
from pathlib import Path
from dan.integration.host_reservation import HostReservation
from dan.testing.landing_folders import folder_case

T0 = 1_000_000.0


class HostReservationTest(unittest.TestCase):
    def setUp(self):
        self.run_dir = Path("/run")
        self.ports = folder_case(self.run_dir, pid=1, localtime=gmtime)
        self.r = HostReservation(self.run_dir, ports=self.ports)

    def test_take_holds_until_its_minutes_run_out(self):
        self.r.take("alphaLLM", 30, "aimodel", "S-208 timed run", T0)
        self.assertEqual(self.r.held("alphaLLM", T0 + 1799)["by"], "aimodel")
        self.assertIsNone(self.r.held("alphaLLM", T0 + 1800))

    def test_file_names_the_holder_reason_and_end(self):
        self.r.take("alphaLLM", 20, "aimodel", "S-129 rate run", T0)
        row = json.loads(self.ports.files.read_text(self.r.folder / "alphaLLM.json"))
        self.assertEqual(row, {"host": "alphaLLM", "by": "aimodel", "reason": "S-129 rate run", "since": T0,
                               "until": T0 + 1200})

    def test_minutes_outside_the_cap_are_refused(self):
        for minutes in (0, -5, 91):
            with self.assertRaises(ValueError, msg=minutes):
                self.r.take("alphaLLM", minutes, "aimodel", "x", T0)
        self.r.take("alphaLLM", 90, "aimodel", "x", T0)
        self.assertIsNone(self.r.held("alphaLLM", T0 + 90 * 60))

    def test_another_holder_is_refused_while_it_holds_and_not_after(self):
        self.r.take("alphaLLM", 10, "aimodel", "timed", T0)
        with self.assertRaises(ValueError) as caught:
            self.r.take("alphaLLM", 10, "bench", "mine", T0 + 60)
        self.assertIn("reserved by aimodel", str(caught.exception))
        self.assertEqual(self.r.take("alphaLLM", 10, "bench", "mine", T0 + 600)["by"], "bench")

    def test_same_holder_replaces_its_end_time(self):
        self.r.take("alphaLLM", 10, "aimodel", "timed", T0)
        self.r.take("alphaLLM", 5, "aimodel", "shorter", T0 + 60)
        self.assertIsNone(self.r.held("alphaLLM", T0 + 60 + 300))

    def test_release_by_holder_ends_it_and_another_cannot(self):
        self.r.take("alphaLLM", 10, "aimodel", "timed", T0)
        self.assertFalse(self.r.release("alphaLLM", "bench", T0 + 1))
        self.assertIsNotNone(self.r.held("alphaLLM", T0 + 1))
        self.assertTrue(self.r.release("alphaLLM", "aimodel", T0 + 1))
        self.assertIsNone(self.r.held("alphaLLM", T0 + 1))
        self.assertTrue(self.r.release("alphaLLM", "aimodel", T0 + 2))   # nothing held: nothing to refuse

    def test_hosts_are_separate(self):
        self.r.take("alphaLLM", 10, "aimodel", "timed", T0)
        self.assertIsNone(self.r.held("mini", T0))

    def test_unreadable_file_holds_nothing(self):
        self.ports.files.ensure_folder(self.r.folder)
        self.ports.files.write_text(self.r.folder / "alphaLLM.json", "{not json")
        self.assertIsNone(self.r.held("alphaLLM", T0))

    def test_a_host_name_with_a_path_in_it_is_refused(self):
        for host in ("../x", "a/b", "", ".hidden"):
            with self.assertRaises(ValueError, msg=host):
                self.r.take(host, 10, "aimodel", "x", T0)
