# codechi:test zut
import os
from types import SimpleNamespace

import pytest

from dan.hooks.zone_guard.option_aliases import option_aliases
from dan.hooks.zone_guard.scratch_folders import scratch_folders
from dan.hooks.zone_guard.refuse_scratch_commit import refuse_scratch_commit
from dan.model.errors import Denied


@pytest.mark.parametrize("args,refused", [
    pytest.param(["-C", "x", "-c", "alias.b=status", "--config-env=alias.b=V", "b"], True, id="shadowed-config-env-alias"),
    pytest.param(["-C", "x", "-c", "alias.b=status", "-c", "alias.a=--config-env=alias.b=V b", "a"], True,
                 id="expansion-config-env-alias"),
    pytest.param(["-C", "x", "-c", "alias.b=a", "-c", "alias.a=--config-env=alias.b=V b", "a"], True,
                 id="loop-expansion-config-env-alias"),
    pytest.param(["-C", "x", "-c", "alias.b=status", "-c", "include.path=f", "b"], True, id="literal-include-alias"),
    pytest.param(["-C", "x", "-c", "alias.b=status", "-c", "alias.a=-c include.path=f b", "a"], True,
                 id="expansion-literal-include-alias"),
    pytest.param(["-C", "x", "-c", "include.path=f", "status"], False, id="literal-include-builtin"),
    pytest.param(["-C", "x", "--config-env=alias.status=V", "status"], False, id="config-env-builtin"),
    pytest.param(["-C", "x", "-c", "alias.b=status", "b"], False, id="readable-status-alias"),
])
def test_refuse_scratch_commit_unread_alias(args, refused):
    i = len(args) - 1
    try:
        refuse_scratch_commit(None, args, i, ["x"], option_aliases(args[:i], {})[0], {}, False, None)
    except Denied as e:
        assert refused, str(e)
        assert "ruling R-1" in str(e)
    else:
        assert not refused


@pytest.mark.parametrize("value,expected", [
    pytest.param("~/x", {"/home/test/x", "/work/~/x"}, id="quoted-tilde-both-folders"),
])
def test_scratch_folders_quoted_tilde(value, expected):
    ctx = SimpleNamespace(
        state=SimpleNamespace(TILDE_QUOTES={"~/x": True}),
        ports=SimpleNamespace(files=SimpleNamespace(realpath=os.path.normpath)),
        expand=lambda path: path.replace("~/", "/home/test/", 1) if path.startswith("~/") else path,
    )
    runs_in, _, _ = scratch_folders(ctx, "/work", [value], [], "/scratch")
    assert expected <= set(runs_in)
