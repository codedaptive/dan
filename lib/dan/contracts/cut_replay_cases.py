_at = "2026-12-26T09:00:00Z"
_top = {"operation": "cut", "id": "replay-top", "group": "lib", "goal": "ship top",
        "done_when": "top done", "at": _at, "actor": "dan"}
_child = {"operation": "cut", "id": "replay-child", "parent": "parent-replay-child", "group": "lib",
          "goal": "ship child", "done_when": "child done", "depends_on": ["producer"],
          "at": _at, "actor": "dan"}

CUT_REPLAY_CASES = [
    {"name": "replay-top", "cut_replay": True, "policy": {}, "results": [],
     "request": [_top, {"operation": "order", "id": "replay-top"}],
     "expected": [{"record": {"id": "replay-top", "state": "cut"}},
                  {"record": {"id": "replay-top", "group": "lib", "parent": None, "goal": "ship top",
                              "done_when": "top done", "attempt_of": None, "dependencies": []}}]},
    {"name": "replay-child", "cut_replay": True, "policy": {}, "results": [],
     "request": [_child, {"operation": "order", "id": "replay-child"}],
     "expected": [{"record": {"id": "replay-child", "state": "cut"}},
                  {"record": {"id": "replay-child", "group": "lib", "parent": "parent-replay-child",
                              "goal": "ship child", "done_when": "child done", "attempt_of": None,
                              "dependencies": ["producer"]}}]},
    {"name": "replay-absent", "cut_replay": True, "policy": {}, "results": [],
     "request": [_top, {"operation": "order", "id": "absent"}],
     "expected": [{"record": {"id": "replay-top", "state": "cut"}}, {"record": None}]},
]
