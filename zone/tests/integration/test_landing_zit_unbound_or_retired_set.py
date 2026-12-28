# codechi:test zit
import shlex
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.landing.folders.zit import cmd_zit
from dan.landing.land_files import RETIRED_SETS_DIR, SETS_FILE
from dan.landing.review.records import read_landing_rows
from dan.landing.shared.records import save_record
from test_landing_sets_held import make_held_set_case


@pytest.mark.parametrize("case", ["unbound-live", "released-live", "retired-member"])
def test_zit_unbound_or_retired_set(tmp_path, monkeypatch, capsys, case):
    ports, team, git, repo, app, _, _, _ = make_held_set_case(
        tmp_path, monkeypatch, "on_full_merge", Path(__file__).resolve().parents[3] / "bin"
    )
    team.m["heads_remote"] = "none"
    base = git(repo, "rev-parse", "main")
    tree = git(app, "rev-parse", "HEAD^{tree}")
    named = "wo-a" if case == "retired-member" else "wo-b"
    tip = git(repo, "commit-tree", tree, "-p", base, "-m", f"app work\n\nWuji-Request: {named}")
    git(repo, "update-ref", "refs/heads/zone/app", tip)
    record = {"named": "2026-12-15", "members": [
        {"zone": "app", "wo": "wo-a"}, {"zone": "web", "wo": "WEB"},
    ]}
    if case == "released-live":
        record["members"][0]["outcome"] = "released"
    if case != "retired-member":
        save_record(ports, team.dir / SETS_FILE, {"pair": record})
    else:
        save_record(ports, team.dir / SETS_FILE, {})
        for member in record["members"]:
            member["outcome"] = "released"
        ports.files.ensure_folder(team.dir / RETIRED_SETS_DIR)
        save_record(ports, team.dir / RETIRED_SETS_DIR / "pair.retired.json", record)
        squash = git(repo, "commit-tree", tree, "-p", base, "-m",
                     f"squash app\n\nWuji-Squash-Of: {tip}\nWuji-Change-Id: unolzkpykzwyxxqluuomttzyymqlnxwk")
        git(repo, "update-ref", "refs/wuji/squash/app", squash)
    team.m["land"]["jin"] = 0
    team.m["lanes"][0]["test"] = f"touch {shlex.quote(str(tmp_path / 'zit-ran'))}"
    tool = tmp_path / "external-bin"
    tool.mkdir()
    runner = tool / "zone-tool"
    runner.write_text('#!/bin/sh\nshift 9\nexec "$@"\n')
    runner.chmod(0o755)
    ports.here = tool
    refresh_with = ports.history.refresh_with
    merges = []

    def refresh(folder, partners=(), *, wait=True):
        if partners:
            merges.append(list(partners))
        return refresh_with(folder, partners, wait=wait)

    monkeypatch.setattr(ports.history, "refresh_with", refresh)
    rows_before = read_landing_rows(team, ports=ports)
    capsys.readouterr()
    try:
        cmd_zit(ports, team, SimpleNamespace(zone="app", fresh=False))
    except SystemExit as stopped:
        exit_code = stopped.code
    else:
        exit_code = 0
    output = capsys.readouterr().out
    assert not merges
    if case == "unbound-live":
        assert exit_code == 5, output
        assert any(line.startswith("zit app: REFUSED:") and
                   all(word in line for word in ("pair", "wo-a", "WEB", "wo-b"))
                   for line in output.splitlines())
        assert read_landing_rows(team, ports=ports) == rows_before
        assert not (tmp_path / "zit-ran").exists()
    else:
        assert exit_code == 0, output
        assert "REFUSED" not in output
        assert any(line.startswith("zit app:") and "pair" in line
                   for line in output.splitlines()) is (case == "retired-member")
        assert "zit app: PASS" in output
        assert (tmp_path / "zit-ran").exists()
