import importlib
import json
from types import SimpleNamespace

import pytest


cl = importlib.import_module("land-v55-setup").load_entry(
    "cl_drain_check", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"}
)


@pytest.mark.parametrize("json_output", [False, True], ids=["text", "json"])
@pytest.mark.parametrize("case, expected", [
    ("clean", []),
    ("request", [("request", "work-a", "app")]),
    ("joined", []),
    ("retired", []),
    ("landed", []),
    ("squash", [("squash", "squash-a", "app")]),
    ("orc-squash", [("squash", "squash-orc", "orc")]),
    ("landing", [("landing", "change-a", "app")]),
    ("batch", [("landing", "change-a", "app"), ("landing", "change-b", "orc")]),
    ("set", [("set", "release-a", None)]),
])
def test_drain_check(monkeypatch, tmp_path, capsys, case, expected, json_output):
    manifest = tmp_path / "team.toml"
    root = tmp_path / "team"
    land = root / "land"
    manifest.write_text(
        f'repo = "{tmp_path / "repo"}"\nworktree_root = "{root}"\nbase = "main"\n'
        '[land]\nv55 = true\n[[lanes]]\nname = "app"\npath = "app"\n'
    )
    monkeypatch.setattr(cl, "jj_config", lambda team: tmp_path / "jj.toml")
    monkeypatch.setattr(cl.codeteam_jj, "squash_out", lambda repo, folder, base, zone, **kwargs: {
        ("squash", "zone/app"): "squash-a", ("orc-squash", "zone/orc"): "squash-orc",
    }.get((case, zone)))
    monkeypatch.setattr(cl, "git", lambda repo, *args, **kwargs: SimpleNamespace(
        returncode=1 if any("zone/" in str(arg) for arg in args) else 0, stdout="base\n", stderr=""
    ))
    if case in {"request", "joined", "retired", "landed"}:
        (land / "wo").mkdir(parents=True)
        suffix = {"retired": ".retired", "landed": ".landed"}.get(case, "")
        record = {"wo": "work-a", "zone": "app"}
        if case == "joined":
            record["joined"] = "2026-01-01"
        (land / "wo" / f"work-a{suffix}.json").write_text(json.dumps(record))
    elif case in {"landing", "batch", "set"}:
        land.mkdir(parents=True)
        members = [{"change_id": "change-a", "zone": "app"}, {"change_id": "change-b", "zone": "orc"}]
        path, record = ("v55-sets.json", {"release-a": {"members": [{"zone": "app", "wo": "work-a"}]}}) if case == "set" else (
            "v55-landing.json", {"batch": members} if case == "batch" else members[0]
        )
        (land / path).write_text(json.dumps(record))

    try:
        code = cl.main([str(manifest), "drain-check"] + (["--json"] if json_output else []))
    except SystemExit as exc:
        code = exc.code
    output = capsys.readouterr()
    assert (code or 0) == (3 if expected else 0)
    if json_output:
        assert json.loads(output.out) == {"open": [
            {"kind": kind, "name": name, "zone": zone} for kind, name, zone in expected
        ]}
    else:
        lines = output.out.splitlines()
        assert len(lines) == len(expected)
        for kind, name, zone in expected:
            prefix = f"{kind} {name}"
            if zone is not None:
                prefix += f" (zone {zone})" if kind in {"request", "squash"} else ""
            assert any(line == prefix or line.startswith(prefix + " ") or line.startswith(prefix + ":") for line in lines)
    if case == "clean":
        assert not land.exists()
