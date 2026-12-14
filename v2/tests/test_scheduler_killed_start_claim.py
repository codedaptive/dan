"""A killed start leaves its claim in the state file and keeps the old sid for a retry."""
import copy
import unittest
from unittest import mock

from codeteam2 import scheduler
from dan.model.scheduler import START_GRACE_S
from dan.policy.start_resumes import start_resumes

from conftest import KilledStartSetup, integration_only


@integration_only
class KilledStartClaimTests(KilledStartSetup, unittest.TestCase):
    def test_killed_start_claim_survives_stale_tick_save(self):
        self.team.save_state({"a": {"sid": "sid-old", "starting_at": 1.0, "first_turn_seen": True}})
        base = self.team.load_state()
        st = copy.deepcopy(base)
        with mock.patch.object(self.team, "write_launch_script", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.rt.start(self.team.session("a"), self.team.load_state())
        self.team.save_state(st, base)
        record = self.team.load_state()["a"]
        self.assertGreater(record["starting_at"], 1.0)
        self.assertEqual(record.get("sid"), "sid-old")
        self.assertIs(record.get("first_turn_seen"), False)

    def test_killed_resume_start_retry_resumes_old_sid(self):
        self.team.save_state({"a": {"sid": "sid-old", "starting_at": 1.0, "first_turn_seen": True}})
        session = self.team.session("a")
        with mock.patch.object(self.team, "write_launch_script", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.rt.start(session, self.team.load_state(), resume=True)
        st2 = self.team.load_state()
        now = st2["a"]["starting_at"] + START_GRACE_S + 1
        with mock.patch.object(scheduler, "ts", return_value=now):
            with mock.patch.object(self.team, "write_launch_script", wraps=self.team.write_launch_script) as write:
                self.assertTrue(self.rt.start(session, st2, resume=start_resumes(st2.get("a", {}), {"resume": True})))
        self.assertEqual(write.call_args.kwargs["resume_sid"], "sid-old")
