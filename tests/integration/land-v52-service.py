#!/opt/homebrew/bin/python3 -u
"""Landing service CLI joins real launchd adapters and plist files, with isolated OS callbacks."""
import contextlib
import io
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("loaded,bootstraps,expected,opaque_error,bounded", [
    ({}, {"com.bob.codeteam-land.sample": [(5, "Bootstrap failed: 5: Input/output error"),
                                          (5, "Bootstrap failed: 5: Input/output error")]},
     ["com.bob.codeteam-land.sample", "com.bob.codeteam-land.sample",
      "com.bob.codeteam-recheck.sample", "com.bob.codeteam-validate.sample"],
     "Bootstrap failed: 5: Input/output error", False),
    ({"com.bob.codeteam-land.sample": 1000}, {},
     ["com.bob.codeteam-recheck.sample", "com.bob.codeteam-validate.sample"], None, True),
], ids=["bootstrap-failure", "still-loaded-at-bound"])
def test_install_continues_after_one_service_fails(loaded, bootstraps, expected, opaque_error, bounded, services):
    p = services
    fake = p.fake(loaded=loaded, bootstraps=bootstraps)
    with p.environment(fake), contextlib.redirect_stdout(io.StringIO()) as output, contextlib.redirect_stderr(output):
        with pytest.raises(SystemExit) as error:
            p.cl.cmd_service(p.team, SimpleNamespace(action="install"))
    assert error.value.code == 1
    text = output.getvalue()
    assert all(label in text for label in ("com.bob.codeteam-land.sample", "com.bob.codeteam-recheck.sample",
                                          "com.bob.codeteam-validate.sample"))
    assert "installed com.bob.codeteam-recheck.sample:" in text
    assert "installed com.bob.codeteam-validate.sample:" in text
    if opaque_error:
        assert any("com.bob.codeteam-land.sample" in line and "not installed" in line and opaque_error in line
                   for line in text.splitlines())
    if bounded:
        assert 95 <= fake.prints["com.bob.codeteam-land.sample"] <= 105
        assert any("com.bob.codeteam-land.sample" in line and "not installed" in line and "still loaded" in line
                   for line in text.splitlines())
    assert [Path(argv[-1]).stem for kind, argv in fake.events if kind == "run" and argv[1] == "bootstrap"] == expected
    assert "com.bob.codeteam-land.sample" in text.splitlines()[-1]


def test_service_install_remove_all_three(services):
    p = services
    fake = p.fake()
    with p.environment(fake) as agents:
        p.cl.cmd_service(p.team, SimpleNamespace(action="install"))
        assert sorted(path.name for path in agents.iterdir()) == [
            "com.bob.codeteam-land.sample.plist", "com.bob.codeteam-recheck.sample.plist",
            "com.bob.codeteam-validate.sample.plist"]
        bootstrap = [argv for kind, argv in fake.events if kind == "run" and argv[1] == "bootstrap"]
        assert len(bootstrap) == 3
        assert {Path(argv[-1]).name for argv in bootstrap} == {
            "com.bob.codeteam-land.sample.plist", "com.bob.codeteam-recheck.sample.plist",
            "com.bob.codeteam-validate.sample.plist"}
        fake.events.clear()
        p.cl.cmd_service(p.team, SimpleNamespace(action="remove"))
        bootouts = [argv[-1] for kind, argv in fake.events if kind == "run" and argv[1] == "bootout"]
        assert len(bootouts) == 3
        assert any(value.endswith("/com.bob.codeteam-land.sample") for value in bootouts)
        assert any(value.endswith("/com.bob.codeteam-recheck.sample") for value in bootouts)
        assert any(value.endswith("/com.bob.codeteam-validate.sample") for value in bootouts)
        assert list(agents.iterdir()) == []


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
