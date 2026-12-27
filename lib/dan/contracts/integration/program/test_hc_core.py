import os
import shutil
import tempfile
from pathlib import Path
from uuid import uuid4

import pytest

from dan.adapters.hc_core import HcServer
from dan.adapters.terminals import SocketTerminals
from dan.fakes.hc_core import FakeHcCore
from dan.fakes.terminals import FakeTerminals


@pytest.fixture
def hc_server_live():
    binary = shutil.which("hc") or str(Path.home() / ".local/bin/hc")
    if not Path(binary).is_file():
        pytest.fail(f"hc binary absent: {binary}")
    root = Path(tempfile.mkdtemp(dir="/tmp"))
    session = "dan-" + uuid4().hex[:12]
    environ = {key: os.environ.get(key, "") for key in ("USER", "LOGNAME", "LANG", "TMPDIR", "HOME")}
    environ["PATH"] = f"{Path.home() / '.local/bin'}{os.pathsep}{os.environ.get('PATH', '')}"
    seat_env = {"SHELL": "/bin/sh"}
    for key in ("RUNTIME", "STATE", "CONFIG", "DATA", "CACHE"):
        folder = root / key.lower()
        folder.mkdir()
        name = "XDG_RUNTIME_DIR" if key == "RUNTIME" else f"XDG_{key}_HOME"
        (environ if key in ("RUNTIME", "STATE") else seat_env)[name] = str(folder)
    core = HcServer(binary, environ, seat_env)
    try:
        yield core, session, lambda s: SocketTerminals.for_session(s, environ)
    finally:
        assert session.startswith("dan-")
        assert Path(environ["XDG_RUNTIME_DIR"]).is_relative_to(root)
        try:
            core.stop(session)
        finally:
            shutil.rmtree(root)


@pytest.fixture(params=["memory", "hc"])
def hc_server(request):
    if request.param == "memory":
        return FakeHcCore(), "dan-fake"
    core, session, _ = request.getfixturevalue("hc_server_live")
    return core, session


@pytest.fixture(params=["memory", "hc"])
def hc_core_terminals(request):
    if request.param == "memory":
        terminals = FakeTerminals()
        return FakeHcCore({"dan-fake": terminals}), "dan-fake", lambda s: terminals
    return request.getfixturevalue("hc_server_live")
