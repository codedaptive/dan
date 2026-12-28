import json

import pytest

from dan.adapters.herdr_app import HerdrAppCommand
from dan.fakes.clock import FakeClock
from dan.fakes.herdr_app import FakeHerdrApp
from dan.fakes.proc import FakeProc
from dan.model.process import Result


@pytest.fixture(params=["fake", "command"])
def herdr_app(request):
    def build(state):
        if request.param == "fake":
            errors = {"hung": "timed out", "app-error": "window unavailable", "window-error": "window unavailable"}
            app = FakeHerdrApp(available=state not in ("missing", "hung"), error=errors.get(state))
            return app, lambda: (app.spaces, app.tabs)

        spaces, tabs = {}, {}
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
            target = spaces if operation == "space.rename" else tabs
            target[data["id"]] = data["name"]
            return 0, Result(0)

        if state != "missing":
            proc.programs["herdr-app"] = program
        return HerdrAppCommand(proc), lambda: (spaces, tabs)

    return build
