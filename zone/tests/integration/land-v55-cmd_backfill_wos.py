"""Backfill published ccwuji work orders without changing other rows."""
import importlib
import json
import os
import sys
from types import SimpleNamespace

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_backfill_wos")
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


@pytest.mark.parametrize("dry_run,landing", [(True, False), (False, False), (False, True)],
                         ids=["dry-run", "rewrite", "landing-refused"])
def test_cmd_backfill_wos(tmp_path, monkeypatch, capsys, dry_run, landing):
    team = SimpleNamespace(dir=tmp_path, repo=tmp_path / "repo", m={}, c=lambda key, default: default)
    team.repo.mkdir()
    record = tmp_path / cl.PUBLISHED_FILE
    before = ('{ "time": "2026-12-07T00:00:00Z", "zone": "a", "change_id": "old", "landed": "old" }\n'
              '{ "time": "2026-12-08T15:32:00Z", "zone": "a", "change_id": "one", "landed": "direct", "no_build": "x" }\n'
              '{ "time": "2026-12-09T00:00:00Z", "zone": "b", "change_id": "two", "landed": "merge" }\n'
              '{ "time": "2026-12-09T00:00:00Z", "zone": "c", "change_id": "kept", "landed": "kept", "wos": [] }\n')
    record.write_text(before)
    if landing:
        (tmp_path / cl.LANDING_FILE).write_text("{}")
    headers = {"direct": "base\nWuji-Change-Id: one\nWuji-Squash-Of: source1\n",
               "merge": "base squash2\nmerge\n", "squash2": "base\nWuji-Change-Id: two\nWuji-Squash-Of: source2\n",
               "old": "base\nWuji-Change-Id: old\nWuji-Squash-Of: source0\n",
               "kept": "base\nWuji-Change-Id: kept\nWuji-Squash-Of: source3\n"}
    ranges = {"base..source1": "Wuji-Request: rwt-alpha\n\x00",
              "base..source2": "Wuji-Request: rwt-beta\n\x00",
              "base..source0": "Wuji-Request: rwt-too-early\n\x00",
              "base..source3": "Wuji-Request: rwt-already-had\n\x00"}
    def git(args, folder, cfg, env):
        assert (folder, cfg, env) == (team.repo, tmp_path / "jj-config.toml", None)
        if args[:3] == ["log", "-1", "--format=%P%n%B"]:
            return SimpleNamespace(stdout=headers[args[3]])
        assert args[:2] == ["log", "--format=%B%x00"]
        return SimpleNamespace(stdout=ranges[args[2]])
    monkeypatch.setattr(cl, "codeteam_jj", SimpleNamespace(history=lambda: "ccwuji", _git=git,
                                                           write_config=lambda path, **values: None))
    args = SimpleNamespace(since="2026-12-08T15:32:00Z", dry_run=dry_run)
    if landing:
        with pytest.raises(SystemExit) as exc:
            cl.cmd_backfill_wos(team, args)
        assert exc.value.code != 0
        assert record.read_text() == before
        return
    cl.cmd_backfill_wos(team, args)
    assert capsys.readouterr().out.splitlines() == [
        '2 a one ["alpha"]', '3 b two ["beta"]',
        "dry run: the record is not written" if dry_run else "filled 2 rows of v55-published.jsonl"]
    if dry_run:
        assert record.read_text() == before
    else:
        original = before.splitlines(keepends=True)
        expected = [original[0],
                    json.dumps({"time": "2026-12-08T15:32:00Z", "zone": "a", "change_id": "one", "landed": "direct", "wos": ["alpha"], "no_build": "x"}) + "\n",
                    json.dumps({"time": "2026-12-09T00:00:00Z", "zone": "b", "change_id": "two", "landed": "merge", "wos": ["beta"]}) + "\n",
                    original[3]]
        assert record.read_text() == "".join(expected)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
