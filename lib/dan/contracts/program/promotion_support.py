def _order_state_case(state, parent):
    child = "state-child"
    raw_state = {"open": "cut", "unknown": "open"}.get(state, state)
    record = None if state == "absent" else ({} if state == "missing" else {"state": raw_state})
    results = [{"operation": "result", "id": child, "result_id": ident, "name": kind, "outcome": "pass",
                "revision": "r1", "scope": "lib", "at": f"2026-12-26T09:03:{second}Z", "actor": "dan",
                "evidence": ["proof"]} for ident, kind, second in
               (("zone", "zone-test", "10"), ("push", "push-verified", "20"))] if state == "closed" else []
    close = {"operation": "close", "id": child, "at": "2026-12-26T09:04:00Z", "actor": "dan",
             "evidence": ["zone", "push"], "removal": "removed"}
    requests = [*results, *([close] if results else []), {"operation": "order", "id": child}]
    expected = ([{"exit_code": 0}] * len(results) + ([{"record": {"state": "closed"}}] if results else [])
                + [{"record": record}])
    return {"name": f"order-state-{state}-{'parent' if parent else 'root'}", "order_state_case": True,
            "state": state, "parent": parent, "policy": {}, "results": [], "request": requests, "expected": expected}


REPORT_CASE = {
    "name": "reports-through-close", "report_case": True, "policy": {}, "results": [],
    "request": [
        {"operation": "cut", "id": "report-child", "group": "lib", "goal": "fixture", "done_when": "done",
         "at": "2026-12-26T09:00:00Z", "actor": "dan"},
        {"operation": "join", "id": "report-child", "revision": "r1", "set": "set-1"},
        {"operation": "zone-test-pass", "id": "report-child", "revision": "r1"},
        {"operation": "push-verified", "id": "report-child", "pushed": "r1", "remote": "r1"},
        *[{"operation": "result", "id": "report-child", "result_id": ident, "name": kind, "outcome": "pass",
           "revision": "r1", "scope": "lib", "at": f"2026-12-26T09:03:{second}Z", "actor": "dan",
           "evidence": ["proof"]} for ident, kind, second in
          (("zone", "zone-test", "10"), ("push", "push-verified", "20"))],
        {"operation": "close", "id": "report-child", "at": "2026-12-26T09:04:00Z", "actor": "dan",
         "evidence": ["zone", "push"], "removal": "removed"},
        {"operation": "order", "id": "report-child"},
    ],
    "expected": [
        {"record": {"id": "report-child", "state": "cut"}},
        {"record": {"id": "report-child", "state": "joined"}},
        {"record": {"id": "report-child", "state": "zone_tested"}},
        {"record": {"id": "report-child", "state": "pushed"}}, {}, {},
        {"record": {"id": "report-child", "state": "closed"}},
        {"record": {"history": [
            {"event": "cut"},
            {"event": {"step": {"join": {"revision": "r1", "set": "set-1"}}}},
            {"event": {"step": {"zone_test_pass": {"revision": "r1", "outcome": "passed"}}}},
            {"event": {"step": {"push_verified": {"pushed": "r1", "remote": "r1"}}}},
            {"event": {"step": {"close": {}}}},
        ], "results": [{"name": "zone-test", "revision": "other-revision", "outcome": "fail"}]}},
    ],
}


FACT_ABSENT_CASE = {"name": "lifecycle-absent", "report_case": True, "absent": True, "policy": {}, "results": [],
                    "request": [{"operation": "order", "id": "absent-child"}],
                    "expected": [{"record": None}]}


def _report_case(kind, *, set_name=None, refused=False):
    import copy

    case = copy.deepcopy(REPORT_CASE)
    case.update(name=f"{kind}-{'refused' if refused else set_name or 'success'}", report_target=kind,
                refused=refused)
    if set_name is None:
        case["request"][1].pop("set")
    else:
        case["request"][1]["set"] = set_name
    if refused:
        target = next(step for step in case["request"] if step["operation"] == kind).copy()
        target["revision" if kind != "push-verified" else "pushed"] = "r2"
        if kind == "push-verified":
            target["remote"] = "r2"
        case["request"].append(target)
        case["expected"].append({"rule": "already-joined" if kind == "join" else "transition-not-allowed"})
    return case


def _prepare_report(policy, case, store):
    cut = case["request"][0]
    policy.cut(cut["id"], store=store, group=cut["group"], goal=cut["goal"], done_when=cut["done_when"],
               at=cut["at"], actor=cut["actor"])
    target = {"join": 1, "zone-test-pass": 2, "push-verified": 3}[case["report_target"]]
    end = (2 if case["report_target"] == "join" else 1) if case["refused"] else target
    for step in case["request"][1:end]:
        if step["operation"] == "join":
            policy.report_join(step["id"], store=store, revision=step["revision"], set=step.get("set"))
        else:
            policy.report_zone_test(step["id"], store=store, revision=step["revision"])


def _seed_fixture(name, children, *, state_order=False):
    steps, answers = [], []
    for state, child, dependencies in children:
        if state not in ("pushed", "closed"):
            continue
        cut = {"operation": "cut", "id": child, "group": "lib" if state_order else child.lower(),
               "goal": "fixture", "done_when": "done", "at": "2026-12-26T09:00:00Z", "actor": "dan",
               "evidence": ["seed-evidence"]}
        if not state_order:
            cut.update(parent=f"parent-{name}", depends_on=list(dependencies))
        steps.extend([cut, {"operation": "join", "id": child, "revision": "r1"},
                      {"operation": "zone-test-pass", "id": child, "revision": "r1"},
                      {"operation": "push-verified", "id": child, "pushed": "r1", "remote": "r1"}])
        answers.extend({"record": {"id": child}} for _ in range(4))
        if state == "closed" and not state_order:
            for ident, kind, second in (("zone", "zone-test", "10"), ("push", "push-verified", "20")):
                steps.append({"operation": "result", "id": child, "result_id": ident, "name": kind,
                              "outcome": "pass", "revision": "r1", "scope": child.lower(),
                              "at": f"2026-12-26T09:03:{second}Z", "actor": "dan", "evidence": ["proof"]})
                answers.append({})
            steps.append({"operation": "close", "id": child, "at": "2026-12-26T09:04:00Z", "actor": "dan",
                          "evidence": ["zone", "push"], "removal": "removed"})
            answers.append({"record": {"id": child, "state": "closed"}})
    return {"name": f"seed-{name}", "policy": {}, "results": [], "request": steps, "expected": answers}


ORDER_STATE_CASES = [_order_state_case(state, parent) for state in ("open", "closed", "withdrawn", "absent")
                     for parent in (False, True)] + [_order_state_case(state, False) for state in ("missing", "unknown")]


def _close_evidence_case(state):
    case = _order_state_case(state, False)
    case["name"] = f"close-evidence-{state}"
    case["close_evidence_case"] = True
    if state != "absent":
        history = [{"event": {"step": {"cut": {}}}, "evidence": ["seed-evidence"]}]
        if state == "closed":
            history.append({"event": {"step": {"close": {}}}, "evidence": ["zone", "push"]})
        case["expected"][-1]["record"] = {"history": history, "evidence": ["seed-evidence", "zone", "push"]}
    return case


CLOSE_EVIDENCE_CASES = [_close_evidence_case(state) for state in ("closed", "absent", "open")]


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
    name = "admission-not-closed"
    holder = f"{name}-a"
    step = _cut_step(name, f"{name}-b")
    step.update(group=holder, attempt_of=holder)
    refusal = {"exit_code": 3, "rule": "attempt-still-open", "spec": "SPEC-promotion-client §3.2(4)"}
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
    for name, zone_outcome, push_outcome, push_kind, push_revision, evidence, superseded, refusal in (
        ("close-valid", "pass", "pass", "push-verified", "r1", ["zone", "push"], False, None),
        ("close-missing", "pass", "pass", "push-verified", "r1", ["zone", "missing"], False, "close-evidence-unresolved"),
        ("close-zone-fail", "fail", "pass", "push-verified", "r1", ["zone", "push"], False, "close-evidence-failed"),
        ("close-push-fail", "pass", "fail", "push-verified", "r1", ["zone", "push"], False, "close-evidence-failed"),
        ("close-held", "held", "pass", "push-verified", "r1", ["zone", "push"], False, "close-evidence-failed"),
        ("close-wrong-kind", "pass", "pass", "approval", "r1", ["zone", "push"], False, "close-evidence-kind"),
        ("close-revision", "pass", "pass", "push-verified", "r2", ["zone", "push"], False, "close-evidence-revision"),
        ("close-superseded", "pass", "pass", "push-verified", "r1", ["zone", "push"], True, "close-evidence-superseded"),
        ("close-failure", "pass", "pass", "push-verified", "r1", ["zone", "push"], False, None),
        ("pending-cleanup", "pass", "pass", "push-verified", "r1", ["zone", "push"], False, None),
        ("resolve-cleanup", "pass", "pass", "push-verified", "r1", ["zone", "push"], False, None),
        ("close-removed", "pass", "pass", "push-verified", "r1", ["zone", "push"], False, None),
        ("close-kept", "pass", "pass", "push-verified", "r1", ["zone", "push"], False, None),
    ):
        child = f"{name}-child"
        results = [
            {"operation": "result", "id": child, "result_id": result_id, "name": kind, "outcome": outcome,
             "revision": revision, "scope": "lib", "at": f"2026-12-26T09:03:{second:02}Z",
             "actor": "dan", "evidence": ["proof"]}
            for result_id, kind, outcome, revision, second in (
                ("zone", "zone-test", zone_outcome, "r1", 10),
                ("push", push_kind, push_outcome, push_revision, 20))
        ]
        if superseded:
            results.append({**results[0], "result_id": "replacement", "supersedes": "zone",
                            "at": "2026-12-26T09:03:30Z"})
        close = {"operation": "close", "id": child, "clean_failed": "busy",
                 "at": "2026-12-26T09:04:00Z", "actor": "dan", "evidence": evidence}
        if name in ("close-removed", "close-kept"):
            close.pop("clean_failed")
            if name == "close-removed":
                close["removal"] = "removed"
            else:
                close["kept"] = ["local.txt", "scratch.db"]
        pending = {"operation": "cleanup-pending"}
        resolved = {"operation": "cleanup-resolved", "id": child,
                    "at": "2026-12-26T09:05:00Z", "actor": "dan", "evidence": ["resolved-evidence"]}
        debt = {"exit_code": 0, "answer": {"ok": True, "pending": [
            {"id": child, "group": child.lower(), "error": "busy"}]}}
        empty = {"exit_code": 0, "answer": {"ok": True, "pending": []}}
        requests = [close, pending, resolved, pending, resolved]
        answers = [_record(child, "closed"), debt, _record(child, "closed"), empty, _record(child, "closed")]
        if name in ("close-removed", "close-kept"):
            removal = close.get("removal") or {"kept": close["kept"]}
            answers[0]["record"]["history"].append({"event": {"step": {"close": {"removal": removal}}}})
        if name == "close-failure":
            view = _child(child, "closed")
            view["cleanup_pending"] = True
            requests.insert(1, {"operation": "feature", "parent": f"parent-{name}"})
            answers.insert(1, {"exit_code": 0, "answer": {"ok": True, "parent": f"parent-{name}",
                                "children": [view], "parent_ready": True}})
        if refusal:
            requests = [close, {"operation": "feature", "parent": f"parent-{name}"}]
            answers = [_record(child, "closed"), {"answer": {"ok": True, "parent": f"parent-{name}",
                       "children": [_child(child, "pushed")], "parent_ready": False}}]
        case = _action_case(name, [("pushed", child, ())], results + requests, [{} for _ in results] + answers)
        case["close_refusal"] = refusal
        cases.append(case)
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
