"""Tests for collect/read_queue_config.py: queue.toml read as the build queue runner reads it."""
import copy
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from deck_support import DIR, QUEUE_TOML, clear_queue_env, put_file  # noqa: E402
from codeteam2.deck.collect.read_queue_config import read_queue_config  # noqa: E402

# What read_queue_config gives when queue.toml says nothing: zone's defaults (INTERFACE.md, "queue.toml").
ZONE_DEFAULTS = {"retention_hours": 24,
                 "classes": {"full": {"guaranteed": 1, "ceiling": 1}, "post": {"guaranteed": 1, "ceiling": 2},
                             "pre": {"guaranteed": 1, "ceiling": 2}, "dev": {"guaranteed": 1, "ceiling": 0}}}


def queue_config(retention=24, **classes):
    """ZONE_DEFAULTS with the given retention and class limits changed."""
    config = copy.deepcopy(ZONE_DEFAULTS)
    config["retention_hours"] = retention
    for name, limits in classes.items():
        config["classes"][name].update(limits)
    return config


class QueueConfigTests(unittest.TestCase):
    """read_queue_config mirrors the runner's load_config, key by key, with zone's defaults: a missing, malformed,
    partial or wrong-typed queue.toml gives the default for what it does not say, and nothing raises."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        clear_queue_env(self)

    def test_read_queue_config(self):
        big = "1" + "0" * 400
        rows = [
            ("the layout is read as INTERFACE gives it", QUEUE_TOML, {
                "retention_hours": 24,
                "classes": {"full": {"guaranteed": 1, "ceiling": 1}, "post": {"guaranteed": 1, "ceiling": 2},
                            "pre": {"guaranteed": 1, "ceiling": 2}, "dev": {"guaranteed": 1, "ceiling": 0}}}),
            ("missing", None, ZONE_DEFAULTS),
            ("malformed", "retention_hours = [\n[classes\n", ZONE_DEFAULTS),
            ("a folder", DIR, ZONE_DEFAULTS),
            ("unreadable bytes", b"\xff\xfe\x00", ZONE_DEFAULTS),
            ("top-level budget, load and swap are not read",
             "budget = 99\nload_max = 3\nswap_max = 0.5\nslot_cost = 4\n", ZONE_DEFAULTS),
            ("partial: what it says and defaults for the rest", "retention_hours = 6\n[classes.pre]\nguaranteed = 2\n",
             queue_config(6, pre={"guaranteed": 2})),
            ("a wrong-typed value gives its default key by key",
             'retention_hours = "soon"\n[classes.full]\nguaranteed = "one"\n[classes.post]\nceiling = [2]\n'
             '[classes.dev]\nceiling = "many"\n', ZONE_DEFAULTS),
            ("a numeric string is read as the runner reads it",
             'retention_hours = "6"\n[classes.pre]\nguaranteed = "2"\n', queue_config(6.0, pre={"guaranteed": 2})),
            ("true is read as one as the runner reads it", "retention_hours = true\n", queue_config(1.0)),
            ("a whole number too big for a float gives its default",
             f"retention_hours = {big}\n[classes.post]\nceiling = {big}\n", ZONE_DEFAULTS),
            ("a nan or infinite value gives its default",
             "retention_hours = inf\n[classes.full]\nceiling = nan\n[classes.pre]\nguaranteed = -inf\n", ZONE_DEFAULTS),
            ("non-table classes gives the class defaults and keeps the retention", "retention_hours = 6\nclasses = 3\n",
             queue_config(6)),
            ("a non-table class entry gives that class its defaults",
             '[classes]\nfull = 3\npost = "x"\n[classes.pre]\nguaranteed = 2\n', queue_config(pre={"guaranteed": 2})),
        ]
        for i, (name, content, want) in enumerate(rows):
            path = self.root / f"queue-{i}.toml"
            if content is not None:
                put_file(path, content)
            with self.subTest(name):
                self.assertEqual(read_queue_config(path), want)


if __name__ == "__main__":
    unittest.main()
