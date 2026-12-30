_at = "2026-12-26T09:00:00Z"
_top = {"operation": "cut", "id": "replay-top", "group": "lib", "goal": "ship top",
        "done_when": "top done", "at": _at, "actor": "dan"}
_child = {"operation": "cut", "id": "replay-child", "parent": "parent-replay-child", "group": "lib",
          "goal": "ship child", "done_when": "child done", "depends_on": ["producer"],
          "at": _at, "actor": "dan"}
_groupless = {"operation": "cut", "id": "groupless-parent", "group": None, "goal": "ship parent",
              "done_when": "parent done", "at": _at, "actor": "dan"}
_groupless_record = {"id": "groupless-parent", "group": None, "parent": None, "goal": "ship parent",
                     "done_when": "parent done", "attempt_of": None, "dependencies": []}
_pinned_groupless = {"revision": "a1876da31", "record": {"group": "", "parent": None}}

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
    {"name": "groupless-parent", "cut_replay": True, "policy": {}, "results": [], "pinned": _pinned_groupless,
     "request": [_groupless, {"operation": "order", "id": "groupless-parent"}],
     "expected": [{"record": {"id": "groupless-parent", "state": "cut"}}, {"record": _groupless_record}]},
    {"name": "groupless-parent-repeat", "cut_replay": True, "policy": {}, "results": [], "repeat": True,
     "pinned": _pinned_groupless,
     "request": [_groupless, {"operation": "order", "id": "groupless-parent"}],
     "expected": [{"record": {"id": "groupless-parent", "state": "cut"}}, {"record": _groupless_record}]},
    {"name": "groupless-child-refused", "cut_replay": True, "policy": {}, "results": [],
     "request": [], "expected": [],
     "invalid_cut": {**_groupless, "id": "groupless-child", "parent": "parent"}},
]
