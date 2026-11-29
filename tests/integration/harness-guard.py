#!/opt/homebrew/bin/python3 -u
"""Harness hook stdin/JSON interface: each row is a command, its cwd and the expected decision."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'share' / 'claude-hooks'))
from harness_guard.refusal import refusal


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


@pytest.mark.parametrize("command,denied", [
    pytest.param('grep rm /ct/bin/codeteam', False, id='a-grep-rm'),
    pytest.param('grep -n touch /ct/bin/codeteam', False, id='a-grep-touch'),
    pytest.param('rg cp /ct/bin/codeteam', False, id='a-rg-cp'),
    pytest.param('grep install /ct/bin/codeteam', False, id='a-grep-install'),
    pytest.param('rg --pre rm /ct/bin/codeteam x', True, id='a-rg-pre-rm'),
    pytest.param("eval 'rm /ct/bin/codeteam'", True, id='a-eval-rm'),
    pytest.param('case x in\n x) rm /ct/bin/codeteam ;;\nesac', True, id='a-case-arm-newline'),
    pytest.param("echo 'rm /ct/bin/codeteam' | sh", True, id='a-echo-pipe-sh'),
    pytest.param('( rm /ct/bin/codeteam )', True, id='a-subshell-spaced-rm'),
    pytest.param('rm /ct/bin/codeteam', True, id='a-rm'),
    pytest.param('xargs rm /ct/bin/codeteam', True, id='a-xargs-rm'),
    pytest.param('find /ct -name codeteam -exec rm {} ;', True, id='a-find-exec-rm'),
    pytest.param('echo /ct/bin/codeteam | xargs rm', True, id='a-pipe-xargs-rm'),
    pytest.param('echo x | tee /ct/bin/codeteam', True, id='a-pipe-tee'),
    pytest.param('sudo rm /ct/bin/codeteam', True, id='a-sudo-rm'),
    pytest.param('nice rm /ct/bin/codeteam', True, id='a-nice-rm'),
    pytest.param("python3 - <<'EOF'\nimport os\nos.system(\"rm /ct/bin/codeteam\")\nEOF\n", True,
                 id='a-heredoc-interpreter-rm'),
    pytest.param("cat <<'EOF' | python3\nimport os\nos.system(\"rm /ct/bin/codeteam\")\nEOF\n", True,
                 id='a-cat-heredoc-pipe-interpreter'),
    pytest.param("cd '/out/c$d' && touch f", False, id='b-cd-quoted-dollar'),
    pytest.param(r'cd /out/c\$d && touch f', False, id='b-cd-escaped-dollar'),
    pytest.param("cd '/out/a{b,c}' && touch f", False, id='b-cd-quoted-braces'),
    pytest.param(r'cd /out/a\{b,c\} && touch f', False, id='b-cd-escaped-braces'),
    pytest.param('for f in /out\ndo\n  cd $f && touch f\ndone', False, id='b-loop-outside'),
    pytest.param('for f in /out /out/sub\ndo\n  cd $f && touch f\ndone', False, id='b-loop-two-outside'),
    pytest.param('for f in a b; do touch $f; done\ncd sub\ntouch x', False, id='b-after-loop-relative-cd'),
    pytest.param("cd '/out/c$d' && git -C /ct commit -m x", True, id='b-cd-dollar-git-c-harness'),
    pytest.param("cd '/out/c$d' && tar -C /ct -xf x.tar", True, id='b-cd-dollar-tar-c-harness'),
    pytest.param("cd '/ct/c$d' && touch f", True, id='b-cd-harness-quoted-dollar'),
    pytest.param("cd '/ct/a{b,c}' && touch f", True, id='b-cd-harness-quoted-braces'),
    pytest.param('cd /out/a{b,c} && touch f', True, id='b-cd-unquoted-braces'),
    pytest.param('for f in /ct\ndo\n  cd $f && touch f\ndone', True, id='b-loop-harness'),
    pytest.param('for f in /out /ct\ndo\n  cd $f && touch f\ndone', True, id='b-loop-mixed'),
    pytest.param('for f in $(ls)\ndo\n  cd $f && touch f\ndone', True, id='b-loop-substitution'),
])
def test_harness_refusal(command, denied):
    assert (refusal('Bash', {'command': command}, '/out', ['/ct']) is not None) is denied


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
