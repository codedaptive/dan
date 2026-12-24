# codechi:test zit
import pytest

from dan.hooks.session import Session
from dan.hooks.zone_guard.check_command import check_command
from dan.model.errors import Denied
from dan.testing.hooks import hook_inputs


@pytest.mark.parametrize("command,refused", [
    pytest.param("cat /devlop/team-beta/team/ledger/decisions.md", True, id="plain-path-memory"),
    pytest.param("cat @/devlop/team-beta/team/ledger/decisions.md", True, id="at-path-memory"),
    pytest.param("cat -xf/devlop/team-beta/team/ledger/decisions.md", True, id="clustered-option-memory"),
    pytest.param("cat -n+/devlop/team-beta/team/ledger/decisions.md", True, id="punctuated-option-memory"),
    pytest.param("cat -f/devlop/team-beta/team/ledger/decisions.md", True, id="single-option-memory"),
    pytest.param("cat -xf/devlop/team-beta/notes.txt", False, id="clustered-option-plain"),
])
def test_memory_read_command(command, refused):
    cwd = "/devlop/team-alpha/workcrews/hooks/repo"
    ctx = Session(**hook_inputs(dict(CODETEAM_SESSION="hooks", CODETEAM_SWT=cwd), cwd=cwd))
    if refused:
        with pytest.raises(Denied) as denied:
            check_command(ctx, command, cwd)
        assert "/devlop/team-beta/team/ledger/decisions.md" in str(denied.value)
    else:
        check_command(ctx, command, cwd)
