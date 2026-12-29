def _child(name, state="cut", dependencies=(), unmet=()):
    return {"id": name, "group": name.lower(), "state": state, "dependencies": list(dependencies),
            "unmet_dependencies": list(unmet), "cleanup_pending": False}


FEATURE_CASES = [
    ("empty", [], [], False),
    ("unmet", [("cut", "B", ("A",)), ("cut", "A", ())],
     [_child("A"), _child("B", dependencies=("A",), unmet=("A",))], False),
    ("producer-closed", [("closed", "A", ()), ("cut", "B", ("A",))],
     [_child("A", "closed"), _child("B", dependencies=("A",))], False),
    ("closed", [("closed", "B", ()), ("closed", "A", ())],
     [_child("A", "closed"), _child("B", "closed")], True),
    ("withdrawn", [("withdrawn", "A", ()), ("cut", "B", ("A",))],
     [_child("A", "withdrawn"), _child("B", dependencies=("A",), unmet=("A",))], False),
    ("closed-and-withdrawn", [("closed", "B", ()), ("withdrawn", "A", ())],
     [_child("A", "withdrawn"), _child("B", "closed")], True),
    ("only-withdrawn", [("withdrawn", "A", ())], [_child("A", "withdrawn")], False),
]


def _action_case(name, seed, requests, expected):
    return {"name": name, "policy": {}, "results": [], "seed": seed,
            "request": requests, "expected": expected}


def _cut_step(name, child, dependencies=()):
    return {"operation": "cut", "id": child, "parent": f"parent-{name}", "group": child.lower(),
            "goal": "fixture", "done_when": "done", "depends_on": list(dependencies),
            "at": "2026-12-26T09:00:00Z", "actor": "dan", "evidence": ["seed-evidence"]}


def _dependency_step(child, producer):
    return {"operation": "add-dependency", "id": child, "depends_on": producer,
            "at": "2026-12-26T10:00:00Z", "actor": "dan", "evidence": ["edge-evidence"]}


def _record(child, state="cut"):
    return {"exit_code": 0, "record": {"id": child, "state": state,
            "history": [{"evidence": ["seed-evidence"]}]}}


def _action_cases():
    cases = []
    for name, child, rule in (("cut-new", "cut-new-b", None),
                              ("cut-duplicate", "cut-duplicate-b", "record-exists"),
                              ("cut-case-clash", "CUT-CASE-CLASH-B", "id-clash")):
        producer = f"{name}-a"
        seed = [("cut", producer, ())]
        if rule:
            seed.append(("cut", child.lower(), ()))
        expected = {"exit_code": 3, "rule": rule} if rule else _record(child)
        requests, answers = [_cut_step(name, child, (producer,))], [expected]
        if not rule:
            requests.append({"operation": "feature", "parent": f"parent-{name}"})
            answers.append({"exit_code": 0, "answer": {"ok": True, "parent": f"parent-{name}",
                            "children": [_child(producer), _child(child, dependencies=(producer,), unmet=(producer,))],
                            "parent_ready": False}})
        cases.append(_action_case(name, seed, requests, answers))
    predecessor, successor = "cut-successor-a", "cut-successor-a-01"
    step = _cut_step("cut-successor", successor)
    step.update(group=predecessor, attempt_of=predecessor)
    old = _child(predecessor, "closed")
    new = _child(successor)
    new.update(group=predecessor, attempt_of=predecessor)
    cases.append(_action_case("cut-successor", [("closed", predecessor, ())],
                              [step, {"operation": "feature", "parent": "parent-cut-successor"}],
                              [_record(successor), {"answer": {"ok": True, "parent": "parent-cut-successor",
                               "children": [old, new], "parent_ready": False}}]))
    for name, attempt_of, refusal in (
            ("admission-group-taken", None, {"rule": "group-taken"}),
            ("admission-not-closed", "admission-not-closed-a",
             {"exit_code": 3, "rule": "attempt-still-open", "spec": "SPEC-promotion-client §3.2(4)"})):
        holder = f"{name}-a"
        step = _cut_step(name, f"{name}-b")
        step["group"] = holder
        if attempt_of:
            step["attempt_of"] = attempt_of
        cases.append(_action_case(name, [("cut", holder, ())], [step], [refusal]))
    for state, operation, expected_rule in (("cut", "new", None), ("closed", "repeat", None),
                                             ("withdrawn", "repeat", None),
                                             ("closed", "new", "transition-not-allowed"),
                                             ("withdrawn", "new", "transition-not-allowed")):
        name = f"edge-{state}-{operation}"
        producer, other, child = f"{name}-a", f"{name}-c", f"{name}-b"
        initial = (producer,) if operation == "repeat" else ()
        added = producer if operation == "repeat" or state == "cut" else other
        seed = [("cut", producer, ()), ("cut", other, ()), (state, child, initial)]
        result = {"exit_code": 3, "rule": expected_rule} if expected_rule else _record(child, state)
        requests, answers = [_dependency_step(child, added)] * 2, [result, result]
        if not expected_rule:
            requests.append({"operation": "feature", "parent": f"parent-{name}"})
            answers.append({"exit_code": 0, "answer": {"ok": True, "parent": f"parent-{name}",
                "children": [_child(producer), _child(child, state, (added,), (added,)), _child(other)],
                "parent_ready": False}})
        cases.append(_action_case(name, seed, requests, answers))
    for name in ("close-failure", "pending-cleanup", "resolve-cleanup"):
        child = f"{name}-child"
        close = {"operation": "close", "id": child, "clean_failed": "busy",
                 "at": "2026-12-26T09:04:00Z", "actor": "dan", "evidence": ["close-evidence"]}
        pending = {"operation": "cleanup-pending"}
        resolved = {"operation": "cleanup-resolved", "id": child,
                    "at": "2026-12-26T09:05:00Z", "actor": "dan", "evidence": ["resolved-evidence"]}
        debt = {"exit_code": 0, "answer": {"ok": True, "pending": [
            {"id": child, "group": child.lower(), "error": "busy"}]}}
        empty = {"exit_code": 0, "answer": {"ok": True, "pending": []}}
        requests = [close, pending, resolved, pending, resolved]
        answers = [_record(child, "closed"), debt, _record(child, "closed"), empty, _record(child, "closed")]
        if name == "close-failure":
            view = _child(child, "closed")
            view["cleanup_pending"] = True
            requests.insert(1, {"operation": "feature", "parent": f"parent-{name}"})
            answers.insert(1, {"exit_code": 0, "answer": {"ok": True, "parent": f"parent-{name}",
                                "children": [view], "parent_ready": True}})
        cases.append(_action_case(name, [("pushed", child, ())], requests, answers))
    child = "close-removed-child"
    cases.append(_action_case("close-removed", [("pushed", child, ())],
                              [{"operation": "close", "id": child, "removal": "removed",
                                "at": "2026-12-26T09:04:00Z", "actor": "dan", "evidence": ["close-evidence"]}],
                              [_record(child, "closed")]))
    return cases


ACTION_CASES = _action_cases()

STORED_RESULTS_CASE = {
    "name": "stored-results",
    "stored_results": True,
    "policy": {},
    "results": [],
    "request": [
        {"operation": "cut", "id": "results-order", "group": "lib", "goal": "fixture",
         "done_when": "done", "at": "2026-12-26T09:00:00Z", "actor": "dan"},
        {"operation": "cut", "id": "empty-order", "group": "lib", "goal": "fixture",
         "done_when": "done", "at": "2026-12-26T09:01:00Z", "actor": "dan"},
        {"operation": "result", "id": "results-order", "result_id": "z-first", "name": "zone-test",
         "outcome": "held", "revision": "r1", "scope": "lib", "at": "2026-12-26T10:00:00Z",
         "actor": "dan", "evidence": ["z-proof", "a-proof"]},
        {"operation": "result", "id": "results-order", "result_id": "a-second", "name": "zone-test",
         "outcome": "fail", "revision": "r2", "scope": "lib", "at": "2026-12-26T11:00:00Z",
         "actor": "reviewer", "evidence": ["second-proof"], "supersedes": "z-first"},
    ],
    "expected": [
        {"record": {"id": "results-order", "state": "cut"}},
        {"record": {"id": "empty-order", "state": "cut"}},
        {},
        {},
    ],
}


def _feature_fixture(case):
    name, children, answer_children, ready = case
    parent = f"parent-{name}"
    return {"name": name, "policy": {}, "results": [],
            "request": [{"operation": "feature", "parent": parent}],
            "expected": [{"exit_code": 0, "answer": {"ok": True, "parent": parent,
                         "children": answer_children, "parent_ready": ready}}]}
