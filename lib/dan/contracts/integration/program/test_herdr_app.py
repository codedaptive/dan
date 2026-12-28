import json
import os
from types import SimpleNamespace
from uuid import uuid4

import pytest

from dan.adapters.herdr_app import HerdrAppCommand
from dan.contracts.integration.program.real_herdr_app import real_herdr_app
from dan.fakes.clock import FakeClock
from dan.fakes.herdr_app import FakeHerdrApp
from dan.fakes.proc import FakeProc
from dan.model.process import Result


@pytest.fixture(params=[
    "fake",
    "command",
    pytest.param(
        "real",
        marks=pytest.mark.skipif(
            not os.environ.get("HERDR_APP_REAL_IDS"),
            reason="real leg needs HERDR_APP_REAL_IDS=<space>,<tab> naming scratch ids the caller owns",
        ),
    ),
])
def herdr_app(request):
    def build(state):
        if request.param == "real":
            space, tab = os.environ["HERDR_APP_REAL_IDS"].split(",", 1)
            ids = SimpleNamespace(space=space, tab=tab)
            app, read = real_herdr_app(request, state, ids)
            return app, read, ids

        ids = SimpleNamespace(space=f"space-{uuid4().hex}", tab=f"tab-{uuid4().hex}")
        if request.param == "fake":
            errors = {"hung": "timed out", "app-error": "window unavailable", "window-error": "window unavailable"}
            app = FakeHerdrApp(available=state != "missing", error=errors.get(state))
            app.know_space(ids.space)
            app.know_tab(ids.tab)
            return app, lambda: (app.spaces, app.tabs), ids

        spaces, tabs = {}, {}
        known_spaces, known_tabs = {ids.space}, {ids.tab}
        proc = FakeProc(FakeClock())

        def program(call):
            if state == "hung":
                return 16.0, Result(0)
            if call.argv == ("herdr-app", "commands"):
                return 0, Result(0)
            if state == "app-error":
                return 0, Result(1, json.dumps({"error": "window unavailable"}, indent=2).encode())
            if state == "window-error":
                return 0, Result(2, stderr=b"herdr-app: window unavailable")
            _, action, operation, payload = call.argv
            if action != "do" or operation not in ("space.rename", "tab.rename"):
                return 0, Result(1)
            data = json.loads(payload)
            kind = "space" if operation == "space.rename" else "tab"
            known = known_spaces if kind == "space" else known_tabs
            if data["id"] not in known:
                return 0, Result(1, json.dumps({"error": f"no {kind} {json.dumps(data['id'])}"}, indent=2).encode())
            target = spaces if kind == "space" else tabs
            target[data["id"]] = data["name"]
            return 0, Result(0)

        if state != "missing":
            proc.programs["herdr-app"] = program
        return HerdrAppCommand(proc), lambda: (spaces, tabs), ids

    return build
