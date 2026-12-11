#!/opt/homebrew/bin/python3 -u
"""Landing service CLI joins real launchd adapters and plist files, with isolated OS callbacks."""
import contextlib
import io
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


def service_names(p):
    """Labels and plist file names by runner subcommand, from land's own service_jobs for the fixture team."""
    jobs = p.cl.service_jobs(p.team)
    labels = {sub: label for label, sub, _plist, _log in jobs}
    plists = {sub: plist.name for _label, sub, plist, _log in jobs}
    prefix = labels["queue-run"].removesuffix(".codeteam-land.sample")
    assert prefix
    assert labels == {"queue-run": f"{prefix}.codeteam-land.sample",
                      "recheck-run": f"{prefix}.codeteam-recheck.sample",
                      "validate-run": f"{prefix}.codeteam-validate.sample"}
    assert plists == {sub: f"{label}.plist" for sub, label in labels.items()}
    return labels, plists


def test_install_continues_after_one_service_fails(services):
    p = services
    labels, _plists = service_names(p)
    land, recheck, validate = labels["queue-run"], labels["recheck-run"], labels["validate-run"]
    fake = p.fake(bootstraps={land: [
        (5, "Bootstrap failed: 5: Input/output error"),
        (5, "Bootstrap failed: 5: Input/output error"),
    ]})
    with p.environment(fake), contextlib.redirect_stdout(io.StringIO()) as output, contextlib.redirect_stderr(output):
        with pytest.raises(SystemExit) as error:
            p.cl.cmd_service(p.team, SimpleNamespace(action="install"))
    assert error.value.code == 1
    text = output.getvalue()
    assert all(label in text for label in (land, recheck, validate))
    assert f"installed {recheck}:" in text
    assert f"installed {validate}:" in text
    assert any(land in line and "not installed" in line
               and "Bootstrap failed: 5: Input/output error" in line for line in text.splitlines())
    assert [Path(argv[-1]).stem for kind, argv in fake.events if kind == "run" and argv[1] == "bootstrap"] == [
        land, land, recheck, validate]
    assert land in text.splitlines()[-1]


def test_service_install_remove_all_three(services):
    p = services
    labels, plists = service_names(p)
    fake = p.fake()
    with p.environment(fake) as agents:
        p.cl.cmd_service(p.team, SimpleNamespace(action="install"))
        assert sorted(path.name for path in agents.iterdir()) == sorted(plists.values())
        bootstrap = [argv for kind, argv in fake.events if kind == "run" and argv[1] == "bootstrap"]
        assert len(bootstrap) == 3
        assert {Path(argv[-1]).name for argv in bootstrap} == set(plists.values())
        fake.events.clear()
        p.cl.cmd_service(p.team, SimpleNamespace(action="remove"))
        bootouts = [argv[-1] for kind, argv in fake.events if kind == "run" and argv[1] == "bootout"]
        assert len(bootouts) == 3
        assert all(any(value.endswith(f"/{label}") for value in bootouts) for label in labels.values())
        assert list(agents.iterdir()) == []


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
