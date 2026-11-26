import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'share' / 'claude-hooks'))
from harness_guard.refusal import refusal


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
