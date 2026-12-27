# codechi:test zit
import pytest

from zone_guard_scratch_fixtures import guard, scratch, workshop_guard


@pytest.mark.parametrize("command,walled,refused,token", [
    pytest.param('python3 -c "open(\'packages/Other/x\',\'w\').write(\'1\')"', True, True,
                 "{repo}/packages/Other/x", id="walled-python-other-write"),
    pytest.param('python3 -c "from pathlib import Path; Path(\'outside/x\').write_text(\'1\')"', True, True,
                 "{repo}/outside/x", id="walled-python-orchestrator-write"),
    pytest.param('node -e "require(\'fs\').writeFileSync(\'packages/Other/x\',\'1\')"', True, True,
                 "{repo}/packages/Other/x", id="walled-node-other-write"),
    pytest.param('perl -e \'open(my $f, ">", "packages/Other/x")\'', True, True,
                 "{repo}/packages/Other/x", id="walled-perl-other-write"),
    pytest.param('perl -e \'open(F, ">packages/Other/x")\'', True, True,
                 "{repo}/packages/Other/x", id="walled-perl-other-two-arg-write"),
    pytest.param('perl -e \'open(my $f, ">", "packages/Widget/x")\'', True, False,
                 None, id="walled-perl-inside-write"),
    pytest.param('python3 -c "open(\'packages/Widget/x\',\'w\').write(\'1\')"', True, False,
                 None, id="walled-python-inside-write"),
    pytest.param('python3 -c "print(open(\'packages/Other/tracked\').read())"', True, False,
                 None, id="walled-python-other-read"),
    pytest.param('python3 -c "open(\'outside/x\',\'w\').write(\'1\')"', False, True,
                 "{repo}/outside/x", id="zoned-python-outside-write"),
    pytest.param('perl -e \'open(my $f, ">", "outside/x")\'', False, True,
                 "{repo}/outside/x", id="zoned-perl-outside-write"),
    pytest.param('perl -e \'open(my $f, ">", "packages/Widget/x")\'', False, False,
                 None, id="zoned-perl-inside-write"),
    pytest.param('python3 -c "open(\'packages/Widget/x\',\'w\').write(\'1\')"', False, False,
                 None, id="zoned-python-inside-write"),
    pytest.param('python3 -c "import json; print(json.load(open(\'package.json\'))[\'x\'].replace(\'a\',\'b\'))"', False,
                 False, None, id="zoned-python-read-mode-letters"),
])
def test_interpreter_writes(guard, command, walled, refused, token):
    guard(command, refused, token, walled=walled)


@pytest.mark.parametrize("session,command,refused", [
    pytest.param("Widget", 'python3 -c "open(\'docs/design/x.md\',\'w\')"', True,
                 id="packages-python-workshop-write"),
    pytest.param("Widget", 'perl -e \'open(my $f, ">", "docs/design/x.md")\'', True,
                 id="packages-perl-workshop-write"),
    pytest.param("Widget", 'node -e "require(\'fs\').writeFileSync(\'docs/design/x.md\',\'1\')"', True,
                 id="packages-node-workshop-write"),
    pytest.param("Kong", 'python3 -c "open(\'docs/design/x.md\',\'w\')"', True,
                 id="kong-python-workshop-write"),
    pytest.param("Widget", 'python3 -c "open(\'README.md\',\'w\')"', False,
                 id="packages-python-non-workshop-write"),
    pytest.param("Widget", 'python3 -c "print(open(\'docs/design/x.md\').read())"', False,
                 id="packages-python-workshop-read"),
    pytest.param("Designer-Dan", 'python3 -c "open(\'docs/design/x.md\',\'w\')"', False,
                 id="designer-python-workshop-write"),
])
def test_interpreter_workshop_writes(workshop_guard, session, command, refused):
    workshop_guard(session, command, refused)
