CORRECTION_CASES = [
    {"name": name, "policy": {}, "results": [],
     "request": ([{"operation": "correction", "input": {**input_data, "threshold": 4,
                   "history": [{**input_data["history"][0]},
                               {key: value for key, value in input_data["history"][1].items()
                                if key not in ("number", "disposition")}]} }] if name == "correction-replay" else []) +
                ([{"operation": "correction", "input": {**input_data, "revision": "r1"}}]
                 if name == "correction-revision-refusal" else []) +
                [{"operation": "correction", "input": input_data}],
     "expected": ([{"answer": {"ok": True, "number": 2, "successor": "part-02",
                                  "disposition": "issue", "replay": False}}] if name == "correction-replay" else []) +
                 ([{"answer": {"ok": True, "number": 1, "successor": "part-01",
                               "disposition": "issue", "replay": True}}] if name == "correction-revision-refusal" else []) +
                 [expected]}
    for name, input_data, expected in (
        ("correction-issue", {"root": "part", "submission_id": "s1", "attempt_of": None,
         "revision": "r1", "threshold": 4, "history": [
             {"submission_id": "s1", "revision": "r1", "evidence": ["proof"], "at": "2026-12-26T09:00:00Z"}]},
         {"answer": {"ok": True, "number": 1, "successor": "part-01", "disposition": "issue", "replay": False}}),
        ("correction-refer", {"root": "part", "submission_id": "s2", "attempt_of": "part-01",
         "revision": "r2", "threshold": 2, "history": [
             {"submission_id": "s1", "revision": "r1", "evidence": ["p1"], "at": "2026-12-26T09:00:00Z", "number": 1,
              "disposition": "issue"},
             {"submission_id": "s2", "revision": "r2", "evidence": ["p2"], "at": "2026-12-26T10:00:00Z"}]},
         {"answer": {"ok": True, "number": 2, "successor": "part-02", "disposition": "refer", "replay": False}}),
        ("correction-replay", {"root": "part", "submission_id": "s2", "attempt_of": "part-01",
         "revision": "r2", "threshold": 2, "history": [
             {"submission_id": "s1", "revision": "r1", "evidence": ["p1"], "at": "2026-12-26T09:00:00Z", "number": 1,
              "disposition": "issue"},
             {"submission_id": "s2", "revision": "r2", "evidence": ["p2"], "at": "2026-12-26T10:00:00Z", "number": 2,
              "disposition": "issue"}]},
         {"answer": {"ok": True, "number": 2, "successor": "part-02", "disposition": "issue", "replay": True}}),
        ("correction-revision-refusal", {"root": "part", "submission_id": "s1", "attempt_of": None,
         "revision": "different", "threshold": 4, "history": [
             {"submission_id": "s1", "revision": "r1", "evidence": ["proof"], "at": "2026-12-26T09:00:00Z", "number": 1,
              "disposition": "issue"}]}, {"exit_code": 2, "rule": "usage", "spec": "SPEC-promotion-client §3.2(1)"}),
        ("correction-three-digits", {"root": "part", "submission_id": "s100", "attempt_of": "part-99",
         "revision": "r100", "threshold": 101, "history": [
             {"submission_id": f"s{n}", "revision": f"r{n}", "evidence": ["proof"],
              "at": "2026-12-26T09:00:00Z"} for n in range(1, 101)]},
         {"answer": {"ok": True, "number": 100, "successor": "part-100", "disposition": "issue", "replay": False}}),
        ("correction-feature-part", {"root": "parent-b", "submission_id": "s1", "attempt_of": None,
         "revision": "r1", "threshold": 4, "history": [
             {"submission_id": "s1", "revision": "r1", "evidence": ["proof"], "at": "2026-12-26T09:00:00Z"}]},
         {"answer": {"ok": True, "number": 1, "successor": "parent-b-01", "disposition": "issue", "replay": False}}),
    )
]
