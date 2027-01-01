import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

if __package__:
    from .ccwko_test_inputs import ccwko_test_inputs
else:
    from ccwko_test_inputs import ccwko_test_inputs


_AT = "2026-12-26T10:00:00Z"
_LATER = "2026-12-26T11:00:00Z"
_REPORT = {"at": _AT, "actor": "lead", "evidence": ("proof",)}
_POLICY = {"transitions": {"zone": {"default": ["zone-test"]}}}


def setUpModule():
    global _inputs
    _inputs = ccwko_test_inputs()
    _inputs.__enter__()


def tearDownModule():
    _inputs.__exit__(None, None, None)


class NativeAdapterContract(unittest.TestCase):
    def setUp(self):
        import ccwkolib
        from dan.adapters.ccwko_lib import CcwkoLib

        self.directory = tempfile.TemporaryDirectory(dir=".")
        self.addCleanup(self.directory.cleanup)
        self.store = str(Path(os.path.relpath(self.directory.name)) / "orders")
        self.native = ccwkolib
        self.adapter_type = CcwkoLib
        self.constructors = {"feature_from_answer": dict,
                             "pending_from_answer": lambda answer: tuple(answer["pending"]),
                             "evaluation_from_answer": dict, "fault": ValueError}
        self.adapter = CcwkoLib(ccwkolib, **self.constructors)

    def cut(self, order, **kwargs):
        return self.adapter.cut(order, store=self.store, group="shared", goal="deliver", done_when="verified",
                                **kwargs, **_REPORT)

    def finish(self, order, **close):
        self.adapter.join(order, store=self.store, revision="r1", **_REPORT)
        self.adapter.zone_test_pass(order, store=self.store, revision="r1", **_REPORT)
        self.adapter.push_verified(order, store=self.store, pushed="r1", remote="r1", **_REPORT)
        return self.adapter.close(order, store=self.store, **close, **_REPORT)

    def test_lifecycle_and_closed_show(self):
        cut = self.cut("part")
        self.assertEqual(cut, self.native.show(self.store, "part"))
        self.assertEqual((cut["id"], cut["state"]), ("part", "cut"))
        self.assertEqual(self.adapter.show("part", store=self.store), cut)
        opened = self.adapter.open_orders(store=self.store)
        self.assertEqual(opened, self.native.open_orders(self.store))
        self.assertEqual([entry["record"]["id"] for entry in opened], ["part"])
        for state, method, kwargs in (
            ("joined", "join", {"revision": "r1"}),
            ("zone_tested", "zone_test_pass", {"revision": "r1"}),
            ("pushed", "push_verified", {"pushed": "r1", "remote": "r1"}),
            ("closed", "close", {"removed": True}),
        ):
            with self.subTest(state=state):
                result = getattr(self.adapter, method)("part", store=self.store, **kwargs, **_REPORT)
                self.assertEqual(result, self.native.show(self.store, "part"))
                self.assertEqual(result["state"], state)
        before = self.native.show(self.store, "part")
        self.assertEqual(self.adapter.show("part", store=self.store), before)
        self.assertEqual(self.adapter.open_orders(store=self.store), [])
        self.assertEqual(self.adapter.close("part", store=self.store, at=_LATER, actor="lead", removed=True), before)
        self.assertEqual(self.native.show(self.store, "part"), before)

    def test_refusal_preserves_store(self):
        self.cut("part")
        root = Path(self.store)
        before = {str(path.relative_to(root)): path.read_bytes() for path in root.rglob("*") if path.is_file()}
        with self.assertRaises(self.native.RuleError) as native_error:
            self.native.cut(self.store, "part", group="shared", goal="deliver", done_when="verified", **_REPORT)
        self.assertEqual(native_error.exception.rule, "record-exists")
        self.assertTrue(native_error.exception.reason)
        with self.assertRaises(ValueError) as caught:
            self.cut("part")
        self.assertEqual(caught.exception.args, ("record-exists", native_error.exception.reason))
        self.assertEqual({str(path.relative_to(root)): path.read_bytes() for path in root.rglob("*") if path.is_file()},
                         before)

    def test_dependency(self):
        self.cut("parent")
        self.cut("producer", parent="parent")
        self.cut("consumer", parent="parent")
        changed = self.adapter.add_dependency("consumer", "producer", store=self.store, **_REPORT)
        self.assertEqual(changed["id"], "consumer")
        self.assertEqual(changed["dependencies"], ["producer"])
        view = self.adapter.feature("parent", store=self.store)
        self.assertEqual(view, self.native.feature(self.store, "parent"))
        consumer = next(child for child in view["children"] if child["id"] == "consumer")
        self.assertEqual(consumer["dependencies"], ["producer"])
        self.assertEqual(consumer["unmet_dependencies"], ["producer"])
        self.assertFalse(view["parent_ready"])
        self.finish("producer", removed=True)
        view = self.adapter.feature("parent", store=self.store)
        self.assertEqual(view, self.native.feature(self.store, "parent"))
        self.assertEqual(next(child for child in view["children"] if child["id"] == "consumer")
                         ["unmet_dependencies"], [])
        self.assertFalse(view["parent_ready"])
        self.finish("consumer", removed=True)
        self.assertTrue(self.adapter.feature("parent", store=self.store)["parent_ready"])

    def test_result_supersession_after_reopening(self):
        self.cut("part")
        self.finish("part", removed=True)
        first = SimpleNamespace(id="first", name="zone-test", outcome="fail",
                                revision="r1", scope="shared", supersedes=None, **_REPORT)
        self.assertIsNone(self.adapter.record_result("part", first, store=self.store))
        reopened = self.adapter_type(self.native, **self.constructors)
        second = SimpleNamespace(id="second", name="zone-test", outcome="pass", revision="r1",
                                 scope="shared", supersedes="first", at=_LATER, actor="lead",
                                 evidence=("new-proof",))
        self.assertIsNone(reopened.record_result("part", second, store=self.store))
        record = self.native.show(self.store, "part")
        self.assertEqual(record["state"], "closed")
        self.assertEqual([item["id"] for item in record["results"]], ["first", "second"])
        self.assertEqual(record["results"][1]["supersedes"], "first")
        evaluation = reopened.evaluate("zone", "main", "r1", "shared", _POLICY, [],
                                       order="part", store=self.store)
        self.assertEqual(evaluation, self.native.evaluate(transition="zone", parent="main", revision="r1",
                                                         scope="shared", policy_json=json.dumps(_POLICY),
                                                         results_json="[]", order="part", store=self.store))
        self.assertIs(evaluation["eligible"], True)
        self.assertIsNone(reopened.record_result("part", first, store=self.store))
        self.assertEqual(self.native.show(self.store, "part"), record)

    def test_cleanup_resolution_is_idempotent(self):
        self.cut("part")
        closed = self.finish("part", clean_failed="folder busy")
        self.assertEqual(closed, self.native.show(self.store, "part"))
        pending = self.adapter.cleanup_pending(store=self.store)
        self.assertEqual(pending, ({"id": "part", "group": "shared", "error": "folder busy"},))
        self.assertEqual(list(pending), self.native.cleanup_pending(self.store))
        report = {"at": _LATER, "actor": "lead", "evidence": ("removed",)}
        result = self.adapter.cleanup_resolved("part", store=self.store, **report)
        record = self.native.show(self.store, "part")
        self.assertEqual(result, record)
        self.assertEqual(record["state"], "closed")
        self.assertEqual(self.native.cleanup_pending(self.store), [])
        self.assertEqual(self.adapter.cleanup_resolved("part", store=self.store, **report), record)
        self.assertEqual(self.native.show(self.store, "part"), record)
        self.assertEqual(self.adapter.cleanup_pending(store=self.store), ())

    def test_correction(self):
        request = {"root": "feature-42", "submission_id": "submission-a", "attempt_of": None,
                   "revision": "rev-a", "threshold": 3, "history": []}
        self.assertEqual(self.adapter.correction(json.dumps(request)),
                         {"number": 1, "successor": "feature-42-01", "disposition": "issue", "replay": False})


class NativeCliParity(NativeAdapterContract):
    def setUp(self):
        super().setUp()
        self.store = str(Path(self.store).resolve())
        self.root = Path(self.directory.name).resolve()
        self.exe = Path(os.environ["CCWKO_EXE"])
        self.assertTrue(self.exe.is_absolute())
        self.assertEqual(hashlib.sha256(self.exe.read_bytes()).hexdigest(),
                         "253ceb1ca47e0a0eeae949b7f14f3841f03c8861ab4531bc8c4eddbca2060fc7")
        self.enterContext(patch.dict(os.environ, {
            "HOME": str(self.root), "XDG_CONFIG_HOME": str(self.root),
            "XDG_DATA_HOME": str(self.root), "XDG_STATE_HOME": str(self.root),
            "TMPDIR": str(self.root), "PATH": os.defpath,
        }, clear=True))
        previous = Path.cwd()
        os.chdir(self.root)
        self.addCleanup(os.chdir, previous)
        self.policy = self.root / "policy.json"
        self.policy.write_text(json.dumps(_POLICY), encoding="utf-8")

    def cli(self, *args):
        result = subprocess.run([str(self.exe), *args, "--json"], cwd=self.root,
                                capture_output=True, text=True, check=False)
        print(f"CLI {args!r}: exit={result.returncode} stdout={result.stdout!r} stderr={result.stderr!r}",
              flush=True)
        return result

    def test_promotion_error_parity(self):
        self.cut("part")
        (Path(self.store) / "torn.json").write_text("{", encoding="utf-8")
        for order, exit_code in (("absent", 4), ("torn", 5)):
            with self.subTest(order=order, exit_code=exit_code):
                cli = self.cli("evaluate", "--transition", "zone", "--parent", "main", "--revision", "r1",
                               "--scope", "shared", "--policy", str(self.policy), "--order", order,
                               "--store", self.store)
                with self.assertRaises(ValueError) as caught:
                    self.adapter.evaluate("zone", "main", "r1", "shared", _POLICY, [],
                                          order=order, store=self.store)
                answer = json.loads(cli.stdout)
                self.assertEqual(cli.returncode, exit_code)
                self.assertEqual(caught.exception.args, (f"exit {exit_code}", answer["reason"]))


if __name__ == "__main__":
    if os.environ.get("DAN_FIXTURE"):
        unittest.main(defaultTest="NativeAdapterContract")
    else:
        lib = Path(os.environ["DAN_LIB"])
        if not lib.is_absolute():
            raise ValueError("DAN_LIB must be absolute")
        sys.path.insert(0, str(lib))
        unittest.main(defaultTest=["NativeCliParity.test_promotion_error_parity"])
