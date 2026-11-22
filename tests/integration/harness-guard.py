#!/opt/homebrew/bin/python3 -u
"""Harness hook stdin/JSON interface: every original command/cwd/decision is a row."""
import pytest


@pytest.mark.parametrize("command,cwd,expected", [
    ('{CT}/bin/codeteam-land {M} finding f --what "drop_seq > hook_seq is never checked"', None, 'allow'),
    ("{CT}/bin/codeteam-land {M} finding f --what 'a > b; rm x | tee y && z'", None, 'allow'),
    ('{CT}/bin/codeteam-land {M} reviewed agent-a6fe02e0c938d7f8a', None, 'allow'),
    ('echo x > {CT}/bin/codeteam-land', None, 'deny'),
    ('{CT}/bin/codeteam-land {M} queue; rm {CT}/teams/moot.toml', None, 'deny'),
    ('{CT}/bin/codeteam-land {M} queue 2>&1 > {CT}/teams/out.txt', None, 'deny'),
    ('{CT}/bin/codeteam-land {M} finding x#y; rm {CT}/teams/moot.toml', None, 'deny'),
    ('echo "x > {CT}/teams/moot.toml', None, 'deny'),
    ('{CT}/bin/uv pip install --python venv/bin/python pkg', None, 'allow'),
    ('PIP_NO_INPUT=1 {CT}/bin/uv pip install --python venv/bin/python pkg', None, 'allow'),
    ('{CT}/bin/uv pip install --target {CT}/lib pkg', None, 'deny'),
    ('{CT}/bin/uv pip list > {CT}/teams/out.txt', None, 'deny'),
    ('git -C {OUT} merge --no-edit x', '{CT}', 'allow'),
    ('git -C {OUT} commit -m x', '{CT}', 'allow'),
    ('cd {OUT} && git commit -m x', '{CT}', 'allow'),
    ('git commit -m x', '{CT}', 'deny'),
    ('git -C {CT}/sub commit -m x', '{CT}', 'deny'),
    ('cd {CT} && git commit -m x', '{OUT}', 'deny'),
    ('git -C {CT} -C {OUT} commit -m x', '{CT}', 'deny'),
    ('git -C {OUT} -C {CT}/sub commit -m x', '{OUT}', 'deny'),
    ('git -C {OUT} -C ../codeteam commit -m x', None, 'deny'),
    ('cd && git commit -m x', '{CT}', 'allow'),
    ('cd - && git commit -m x', '{CT}', 'deny'),
    ('cd {OUT} && rm ../codeteam/teams/moot.toml', None, 'deny'),
    ('rm ../codeteam/teams/moot.toml', '{OUT}', 'deny'),
    ('cd {OUT} && rm ../outside/x', '{CT}', 'allow'),
    ('cd -P && git commit -m x', '{CT}', 'allow'),
    ('cd {CT} || cd {OUT}; git commit -m x', None, 'deny'),
    ('cd {OUT} || cd {CT}; git commit -m x', '{CT}', 'allow'),
    ('cd {OUT} || git commit -m x', '{CT}', 'deny'),
    ('cd {OUT} || true | git commit -m x', '{CT}', 'deny'),
    ('cd {CT} || git commit -m x', None, 'allow'),
    ('cd {OUT} | git commit -m x', '{CT}', 'deny'),
    ('cd {OUT} & git commit -m x', '{CT}', 'deny'),
    ('cd {OUT} && true & git commit -m x', '{CT}', 'deny'),
    ('cd {CT} 2>&1 && git commit -m x', None, 'deny'),
    ('cd {OUT} 2>&1 && git commit -m x', '{CT}', 'allow'),
    ('cd {CT} >/dev/null && git commit -m x', None, 'deny'),
    ('echo x >| {CT}/teams/out.txt', None, 'deny'),
    ('{CT}/bin/codeteam-land {M} queue &> {CT}/teams/out.txt', None, 'deny'),
    ('{CT}/bin/codeteam-land {M} queue 2>&1 | tail -3', None, 'allow'),
    ('cd {OUT} & >/dev/null && git commit -m x', '{CT}', 'deny'),
])
def test_harness_guard(command, cwd, expected, harness_decide):
    assert harness_decide(command, cwd) == expected


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
