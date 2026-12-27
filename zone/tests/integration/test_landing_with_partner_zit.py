# codechi:test zit
import json
import shlex
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.landing.approval.squash import cmd_squash
from dan.landing.checks.command import tool_check
from dan.landing.folders import join as joining
from dan.landing.folders.retirement import retire_request
from dan.landing.folders.zit import cmd_zit
from dan.landing.land_files import RETIRED_SETS_DIR, SETS_FILE
from dan.landing.review.records import read_landing_rows
from dan.landing.shared.records import save_record
from test_landing_sets_held import make_held_set_case


@pytest.mark.parametrize("partner", [True, False, "set-partner-not-joined", "with-partner-failing",
                                     "released-partner-not-joined"],
                         ids=["with-partner", "no-partner", "set-partner-not-joined", "with-partner-failing",
                              "released-partner-not-joined"])
def test_zit_with_request_partner(tmp_path, monkeypatch, capsys, partner):
    ports, team, git, repo, app, web, wo, _ = make_held_set_case(
        tmp_path, monkeypatch, "on_full_merge" if partner else "outside_set",
        Path(__file__).resolve().parents[3] / "bin",
    )
    team.m["heads_remote"] = "none"
    sets = json.loads((team.dir / SETS_FILE).read_text())
    save_record(ports, team.dir / SETS_FILE, {})
    team.m["land"]["jin"] = 0
    team.m["land"]["check_command"] = ["sh", "-c", "printf '{\"exit\":0,\"findings\":[]}'"]
    assert tool_check(ports, team, app, wo, []) == 0
    assert tool_check(ports, team, web, "WEB", []) == 0
    joining.cmd_join(ports, team, SimpleNamespace(wo=wo))
    if partner not in ("set-partner-not-joined", "released-partner-not-joined"):
        joining.cmd_join(ports, team, SimpleNamespace(wo="WEB"))
    if partner in ("set-partner-not-joined", "released-partner-not-joined"):
        record_path = team.wo_file("APP")
        record = json.loads(record_path.read_text())
        record["partners"] = []
        save_record(ports, record_path, record)
        if partner == "released-partner-not-joined":
            sets["pair"]["members"][0].update(outcome="kept", reason="conflict")
            sets["pair"]["members"][1]["outcome"] = "released"
        save_record(ports, team.dir / SETS_FILE, sets)
    refresh_with = ports.history.refresh_with
    merges = []

    def refresh(folder, partners=(), *, wait=True):
        if partners:
            merges.append(partners)
        return refresh_with(folder, partners, wait=wait)

    monkeypatch.setattr(ports.history, "refresh_with", refresh)
    tool = tmp_path / "external-bin"
    tool.mkdir()
    runner = tool / "zone-tool"
    runner.write_text('#!/bin/sh\nshift 9\nexec "$@"\n')
    runner.chmod(0o755)
    ports.here = tool
    team.m["lanes"][0]["test"] = "test -f app/file"
    if partner == "set-partner-not-joined":
        team.m["lanes"][0]["test"] = f"touch {shlex.quote(str(tmp_path / 'zit-ran'))}"
    if partner == "with-partner-failing":
        team.m["lanes"][0]["test"] = "test -f app/does-not-exist"
    rows_before = read_landing_rows(team, ports=ports)
    capsys.readouterr()
    try:
        cmd_zit(ports, team, SimpleNamespace(zone="app", fresh=False))
    except SystemExit as stopped:
        exit_code = stopped.code
    else:
        exit_code = 0
    output = capsys.readouterr().out
    if partner == "set-partner-not-joined":
        assert exit_code == 5, output
        assert any(line.startswith("zit app: REFUSED:") and "web" in line and "WEB" in line
                   for line in output.splitlines())
        assert read_landing_rows(team, ports=ports) == rows_before
        assert not (tmp_path / "zit-ran").exists()
        return
    if partner == "with-partner-failing":
        assert exit_code == 3, output
        assert "zit app: FAIL" in output
        assert read_landing_rows(team, ports=ports)[-1]["passed"] is False
        return
    assert exit_code == 0, output
    assert "zit app: PASS" in output
    if partner == "released-partner-not-joined":
        return
    assert not merges
    rows = read_landing_rows(team, ports=ports)
    assert len(rows) == 1
    row = rows[0]
    assert row["zit"] == "zone/app"
    assert row["passed"] is True
    assert row["commit"] == git(repo, "rev-parse", "zone/app")
    assert "with" not in row and "origin" not in row


@pytest.mark.parametrize("case", ["at-base", "behind-base", "partner-moved-joined"])
def test_zit_set_partner_at_tested_tip(tmp_path, monkeypatch, capsys, case):
    ports, team, git, repo, app, web, _, _ = make_held_set_case(
        tmp_path, monkeypatch, "on_full_merge", Path(__file__).resolve().parents[3] / "bin"
    )
    team.m["heads_remote"] = "none"
    base = git(repo, "rev-parse", "main")
    app_tip = git(repo, "commit-tree", git(app, "rev-parse", "HEAD^{tree}"), "-p", base,
                  "-m", "app work\n\nWuji-Request: APP")
    git(repo, "update-ref", "refs/heads/zone/app", app_tip)
    web_tip = base
    if case == "behind-base":
        web_tip = git(repo, "commit-tree", git(web, "rev-parse", "HEAD^{tree}"), "-p", base, "-m", "web work")
        git(repo, "update-ref", "refs/heads/main", web_tip)
    git(repo, "update-ref", "refs/heads/zone/web", web_tip)
    save_record(ports, team.dir / SETS_FILE, {"pair": {"named": "2026-12-15", "members": [
        {"zone": "app", "wo": "APP"}, {"zone": "web", "wo": "WEB"},
    ]}})
    retire_request(ports, team, {**team.wo("WEB"), "joined": "2026-12-15"}, "join", quiet=True)
    team.m["land"]["jin"] = 0
    team.m["lanes"][0]["test"] = "true"
    tool = tmp_path / "external-bin"
    tool.mkdir()
    runner = tool / "zone-tool"
    runner.write_text('#!/bin/sh\ntouch "$(dirname "$0")/ran"\nshift 9\nexec "$@"\n')
    runner.chmod(0o755)
    ports.here = tool
    refresh_with = ports.history.refresh_with
    calls = []

    def refresh(folder, partners=(), *, wait=True):
        answer = refresh_with(folder, partners, wait=wait)
        if partners:
            calls.append((list(partners), answer))
            if case == "behind-base" and answer[0] is not None:
                return None, ()
        return answer

    monkeypatch.setattr(ports.history, "refresh_with", refresh)
    capsys.readouterr()
    try:
        cmd_zit(ports, team, SimpleNamespace(zone="app", fresh=False))
    except SystemExit as stopped:
        exit_code = stopped.code
    else:
        exit_code = 0
    output = capsys.readouterr().out
    rows = read_landing_rows(team, ports=ports)
    assert [partners for partners, _ in calls] == [["web"]]
    if case == "behind-base":
        assert exit_code == 3, output
        assert "zit app: FAIL: no landing set merge" in output
        assert not (tool / "ran").exists()
        assert not any(row.get("passed") for row in rows)
        return
    assert calls[0][1][0] is None
    assert exit_code == 0, output
    assert "zit app: PASS" in output
    assert (tool / "ran").exists()
    assert rows[-1]["passed"] is True
    assert rows[-1]["commit"] == git(repo, "rev-parse", "zone/app")
    assert rows[-1]["zit"] == "zone/app"
    assert "with" not in rows[-1] and "origin" not in rows[-1]
    if case == "at-base":
        return
    assert rows[-1]["tip"] == app_tip
    web_tip = git(repo, "commit-tree", git(web, "rev-parse", "HEAD^{tree}"), "-p", base, "-m", "web work")
    git(repo, "update-ref", "refs/heads/zone/web", web_tip)
    tree = git(repo, "merge-tree", "--write-tree", app_tip, web_tip)
    joined = git(repo, "commit-tree", tree, "-p", app_tip, "-p", web_tip, "-m", "join web")
    git(repo, "update-ref", "refs/heads/zone/app", joined)
    (tool / "ran").unlink()
    cmd_zit(ports, team, SimpleNamespace(zone="app", fresh=False))
    output = capsys.readouterr().out
    assert (tool / "ran").exists(), output
    assert "zit app: PASS" in output
    assert "carried from" not in output
    new_rows = read_landing_rows(team, ports=ports)
    assert len(new_rows) == len(rows) + 1
    assert new_rows[-1]["zit"] == "zone/app"
    assert new_rows[-1]["commit"] == git(repo, "rev-parse", "zone/app") == joined
    assert new_rows[-1]["passed"] is True
    assert "with" not in new_rows[-1] and "origin" not in new_rows[-1]
    ref = "refs/wuji/squash/app"
    before = ports.git_history.refs(str(repo), (ref,))
    cmd_squash(ports, team, SimpleNamespace(zone="app", message=None, fixes=[]))
    assert ports.git_history.refs(str(repo), (ref,)) != before
    assert "squash " in capsys.readouterr().out


@pytest.mark.parametrize(
    ("word", "reverted", "members", "expected"),
    [
        pytest.param("other", False, ["app", "web"], ["web"], id="cut-zone"),
        pytest.param("other", True, ["app", "web"], ["web"], id="reverted-cut-zone"),
        pytest.param("other/OTHERWO", False, ["app", "web"], ["web"], id="cut-request"),
        pytest.param(None, False, ["app", "other", "web"], ["other", "web"], id="set-order"),
    ],
)
def test_zit_set_partners_only(tmp_path, monkeypatch, capsys, word, reverted, members, expected):
    ports, team, git, repo, app, web, _, _ = make_held_set_case(
        tmp_path, monkeypatch, "on_full_merge", Path(__file__).resolve().parents[3] / "bin"
    )
    team.m["lanes"].append({"name": "other", "path": "other"})
    team.zones["other"] = ["other"]
    ports.history.wuji.initialize(repo, "main", "integration", team.zones, replace=True)
    base = git(repo, "rev-parse", "main")
    web_tree = git(web, "rev-parse", "HEAD^{tree}")
    for zone in ("web", "other"):
        tip = git(repo, "commit-tree", web_tree, "-p", base, "-m", f"{zone} work")
        git(repo, "update-ref", f"refs/heads/zone/{zone}", tip)
    app_tip = git(repo, "commit-tree", git(app, "rev-parse", "HEAD^{tree}"), "-p", base,
                  "-m", "app work\n\nWuji-Request: APP")
    if reverted:
        app_tip = git(repo, "commit-tree", git(repo, "rev-parse", "main^{tree}"), "-p", app_tip,
                      "-m", "revert app work")
    git(repo, "update-ref", "refs/heads/zone/app", app_tip)
    team.save_wo({**team.wo("APP"), "joined": "2026-12-15", "partners": [word] if word else []})
    retire_request(ports, team, {**team.wo("WEB"), "joined": "2026-12-15"}, "join", quiet=True)
    save_record(ports, team.dir / SETS_FILE, {"pair": {"named": "2026-12-15", "members": [
        {"zone": zone, "wo": {"app": "APP", "web": "WEB", "other": "OTHERWO"}[zone]}
        for zone in members
    ]}})
    team.m["land"]["jin"] = 0
    team.m["heads_remote"] = "none"
    team.m["lanes"][0]["test"] = "true"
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
    capsys.readouterr()
    try:
        cmd_zit(ports, team, SimpleNamespace(zone="app", fresh=False))
    except SystemExit as stopped:
        exit_code = stopped.code
    else:
        exit_code = 0
    captured = capsys.readouterr()
    assert merges == [expected]
    assert exit_code == 0, captured.out + captured.err
    row = read_landing_rows(team, ports=ports)[-1]
    assert row["passed"] is True
    assert row["with"] == {zone: git(repo, "rev-parse", f"zone/{zone}") for zone in expected}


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
