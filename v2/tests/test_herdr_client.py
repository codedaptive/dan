"""Tests for the herdr client's action tracking and its launchd labels, without contacting launchd or herdr."""
import importlib
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import pytest
from dan.model.errors import HerdrError
from dan.model.jobs import herdr_label

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2 import herdr  # noqa: E402

herdr_run = importlib.import_module("codeteam2.herdr.herdr_run")


@pytest.mark.parametrize("method,args,options,expected_timeout,wait", [
    pytest.param("run", ("pane", "list"), {}, 30, False, id="run-default"),
    pytest.param("run", ("pane", "list"), {"timeout": 10}, 10, False, id="run-explicit-timeout"),
    pytest.param("agent_screen", ("p",), {}, 30, False, id="screen-default"),
    pytest.param("agent_prompt", ("p", "hi"), {}, 30, False, id="prompt-default"),
    pytest.param("agent_prompt", ("p", "hi"), {"wait": True}, 30, True, id="prompt-wait-default"),
])
def test_herdr_command_timeouts(method, args, options, expected_timeout, wait):
    response = subprocess.CompletedProcess([], 0, '{"result": {}}', "")
    with patch.object(herdr_run.subprocess, "run", return_value=response) as run:
        getattr(herdr.Herdr("scratch"), method)(*args, **options)
    argv = run.call_args.args[0]
    assert ("--wait" in argv) is wait
    timeout = run.call_args.kwargs.get("timeout")
    assert timeout == expected_timeout


class TestHerdrActionTracking(unittest.TestCase):
    def test_agent_get_returns_agent_and_uses_get_argv(self):
        agent = {"agent": "claude", "agent_status": "idle", "name": "a", "pane_id": "w1:p1",
                 "state_change_seq": 55, "terminal_id": "term_x", "workspace_id": "w1"}
        import json
        response = subprocess.CompletedProcess([], 0, json.dumps({"result": {"agent": agent}}), "")
        with patch.object(herdr_run.subprocess, "run", return_value=response) as run:
            self.assertEqual(herdr.Herdr("scratch").agent_get("w1:p1"), agent)
        self.assertEqual(run.call_args.args[0], [herdr.HERDR_BIN, "agent", "get", "w1:p1"])

    def test_last_action_tracks_mutations_after_call_but_not_reads_or_display(self):
        clock = [10.0]
        def command(argv, **kwargs):
            clock[0] += 1
            return subprocess.CompletedProcess(argv, 0, '{"result": {}}', "")
        with patch.object(herdr_run.subprocess, "run", side_effect=command), patch.object(herdr_run.time, "monotonic", lambda: clock[0]):
            client = herdr.Herdr("scratch")
            self.assertEqual(client.last_action, 0.0)
            for args in (("pane", "list"), ("agent", "list"), ("workspace", "list"), ("tab", "list"),
                         ("pane", "read", "p"), ("agent", "read", "p"), ("agent", "get", "p"),
                         ("status",), ("notification", "show", "x"), ("pane", "report-metadata", "p")):
                client.run(*args)
                self.assertEqual(client.last_action, 0.0, args)
            for args in (("pane", "run", "p", "x"), ("agent", "prompt", "p", "x"), ("pane", "close", "p")):
                client.run(*args)
                self.assertEqual(client.last_action, clock[0], args)
            client.run("pane", "list")
            self.assertEqual(client.last_action, clock[0] - 1)

    def test_last_action_tracks_failed_mutation_after_call(self):
        clock = [4.0]
        def command(argv, **kwargs):
            clock[0] = 8.0
            return subprocess.CompletedProcess(argv, 1, '{"error": {"code": "failed"}}', "")
        with patch.object(herdr_run.subprocess, "run", side_effect=command), patch.object(herdr_run.time, "monotonic", lambda: clock[0]):
            client = herdr.Herdr("scratch")
            with self.assertRaises(HerdrError):
                client.run("pane", "close", "p")
            self.assertEqual(client.last_action, 8.0)
        def timeout(argv, **kwargs):
            clock[0] = 12.0
            raise subprocess.TimeoutExpired(argv, 60)
        with patch.object(herdr_run.subprocess, "run", side_effect=timeout), patch.object(herdr_run.time, "monotonic", lambda: clock[0]):
            with self.assertRaises(Exception) as raised:
                client.run("pane", "close", "p")
            self.assertEqual(client.last_action, 12.0)
            self.assertIsInstance(raised.exception, HerdrError)
            self.assertEqual(raised.exception.code, "timeout")


class TestLaunchdLabel(unittest.TestCase):
    def test_examples_and_distinct_labels(self):
        prefix = "com.codeteam.codeteam2.herdr."
        examples = {
            "codeteam": "codeteam",
            "a_b": "a_5fb",
            "a b": "a_20b",
            "a/b": "a_2fb",
            "a_20b": "a_5f20b",
            "AZaz09.-": "AZaz09.-",
            "é": "_c3_a9",
        }
        labels = [herdr_label(session) for session in examples]
        self.assertEqual(labels, [prefix + suffix for suffix in examples.values()])
        self.assertEqual(len(labels), len(set(labels)))
