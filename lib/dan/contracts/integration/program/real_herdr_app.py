import json

import pytest

from dan.adapters.herdr_app import HerdrAppCommand
from dan.adapters.proc import ProcAdapter


def real_herdr_app(request, state, ids):
    if state == "app-error":
        pytest.skip("row runs on the fake and command legs only because the real app cannot produce it on demand")
    if state in ("window-error", "hung"):
        pytest.skip("row runs on the fake and command legs only: the suite cannot set the window up to refuse or hang; loop's real-app observation covers it")
    proc = ProcAdapter()
    app = HerdrAppCommand(proc, binary="herdr-app-absent" if state == "missing" else "herdr-app")
    restore_app = HerdrAppCommand(proc)

    def names():
        result = proc.capture(["herdr-app", "ls"])
        result.check_returncode()
        spaces = json.loads(result.stdout).get("spaces", [])
        return (
            {s["id"]: s.get("name") for s in spaces if s["id"] == ids.space},
            {t["id"]: t.get("name") for s in spaces for t in s.get("tabs", []) if t["id"] == ids.tab},
        )

    original_spaces, original_tabs = names()

    def read():
        spaces, tabs = names()
        return (
            {key: name for key, name in spaces.items() if original_spaces.get(key) != name},
            {key: name for key, name in tabs.items() if original_tabs.get(key) != name},
        )

    def restore():
        spaces, tabs = read()
        for key, name in original_spaces.items():
            if key in spaces:
                restore_app.name_space(key, name)
        for key, name in original_tabs.items():
            if key in tabs:
                restore_app.name_tab(ids.space, key, name)

    request.addfinalizer(restore)
    return app, read
