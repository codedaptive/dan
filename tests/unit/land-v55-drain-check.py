import importlib
import json
import sys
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
    ("receipt-root", []),
    ("receipt-nested", []),
    ("receipt-and-code", [("zone", "app", "app")]),
    ("renamed", [("zone", "app", "app")]),
    ("not-ancestor", [("zone", "app", "app")]),
    ("diff-failed", [("zone", "app", "app")]),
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
    zone_cases = {
        "receipt-root": (0, 0, "validation/jin/tests-unit/abc.json\n.jin/x\n"),
        "receipt-nested": (0, 0, "pkg/validation/jin/abc.json\npkg/.jin/x\n"),
        "receipt-and-code": (0, 0, "validation/jin/tests-unit/abc.json\nbin/x.py\n"),
        "renamed": (0, 0, "validation/jin/x.py\n"),
        "not-ancestor": (1, 0, "validation/jin/tests-unit/abc.json\n"),
        "diff-failed": (0, 1, ""),
    }
    ancestor_rc, diff_rc, names = zone_cases.get(case, (0, 0, ""))
    answers = {
        "refs/heads/main^{commit}": {"returncode": 0, "stdout": "base\n"},
        "refs/heads/zone/app^{commit}": {"returncode": 0 if case in zone_cases else 1, "stdout": "zonecommit\n"},
        "merge-base": {"returncode": ancestor_rc, "stdout": ""},
        "diff": {"returncode": diff_rc, "stdout": names},
    }
    monkeypatch.setattr(cl, "git", lambda repo, *args, **kwargs: SimpleNamespace(
        **({"returncode": 0, "stdout": "bin/x.py\nvalidation/jin/x.py\n"}
           if case == "renamed" and args[0] == "diff" and "--no-renames" in args else
           answers.get(args[-1] if args[0] == "rev-parse" else args[0], {"returncode": 1, "stdout": ""})), stderr=""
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
                prefix += f" (zone {zone})" if kind in {"request", "squash", "zone"} else ""
            assert any(line == prefix or line.startswith(prefix + " ") or line.startswith(prefix + ":") for line in lines)
    if case == "clean":
        assert not land.exists()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
