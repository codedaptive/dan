# codechi:test zut
import pytest

from dan.testing.zone import fake_tree
from dan.zone.plan import plan_tests


REAL_REQUESTS = (
    "import os, shutil, subprocess\nfrom pathlib import Path\nimport pytest\n"
    "from dan.fakes.ccjin import FakeJin\n\n"
    "def real_request(tmp_path, monkeypatch, *, lock=False, extra=False):\n"
    "    def git(cwd, *args):\n        return subprocess.run(args, cwd=cwd)\n"
    "    return git\n"
)
LAND_HELPERS = {
    "tests/unit/landing_cases.py": "import pytest\n\n@pytest.fixture\ndef landing_case():\n    return None\n",
    "tests/unit/land_review_cases.py": "import pytest\n\nclass ReviewCase:\n    def build(self):\n        return None\n",
    "tests/integration/stub_tmutil.py": "from pathlib import Path\n\ndef stub_tmutil(folder: Path):\n    return str(folder)\n",
}
ZONE_TREE = {
    "zone/tests/integration/real_requests.py": REAL_REQUESTS,
    "zone/tests/integration/test_flow.py": "def test_flow(): pass\n",
}


@pytest.mark.parametrize("files,rel,owned,group,runs,skipped", [
    pytest.param(ZONE_TREE, "zone", True, "integration", [("py", "zone")],
                 [("zone/tests/integration/real_requests.py", "helper")], id="helper-module-no-leg-zone-folder"),
    pytest.param(ZONE_TREE, "zone/tests/integration/real_requests.py", True, "integration", [],
                 [("zone/tests/integration/real_requests.py", "helper")], id="helper-module-no-leg-zone-file"),
    pytest.param(ZONE_TREE, "zone/tests/integration/real_requests.py", False, "unit", [],
                 [("zone/tests/integration/real_requests.py", "helper")], id="helper-module-no-leg-direct-other-group"),
    pytest.param(ZONE_TREE, "zone/tests/integration/real_requests.py", True, "validation", [],
                 [("zone/tests/integration/real_requests.py", "helper")], id="helper-module-no-leg-owned-other-group"),
    pytest.param({"tests/validation/support.py": "import os\n"}, "tests", False, "unit", [],
                 [("tests/validation/support.py", "helper")], id="helper-module-no-leg-unowned-folder"),
    pytest.param({"tests/unit/support.py": ""}, "tests/unit/support.py", True, "unit", [],
                 [("tests/unit/support.py", "helper")], id="helper-module-no-leg-empty"),
    pytest.param({"tests/integration/tool.py": 'if __name__ == "__main__":\n    pass\n'},
                 "tests/integration/tool.py", True, "integration", [("script", "tests/integration/tool.py")], [],
                 id="script-with-main-runs"),
    pytest.param({"tests/integration/tool.py": 'if __name__ == "__main__":\n    pass\n'},
                 "tests/integration/tool.py", True, "unit", [], [("tests/integration/tool.py", "integration")],
                 id="script-with-main-runs-other-group"),
    pytest.param({"tests/integration/check_env.py": "import os\nassert os.sep\n"},
                 "tests/integration/check_env.py", True, "integration", [("script", "tests/integration/check_env.py")], [],
                 id="script-with-top-level-assert-runs"),
    pytest.param({"tests/integration/check_env.py": "import os\nassert os.sep\n"},
                 "tests/integration/check_env.py", True, "unit", [], [("tests/integration/check_env.py", "integration")],
                 id="script-with-top-level-assert-other-group"),
    pytest.param({"tests/unit/check.py": "def check(x):\n    assert x\n    return x\n"},
                 "tests/unit/check.py", True, "unit", [], [("tests/unit/check.py", "helper")],
                 id="indented-assert-stays-helper"),
    pytest.param({"tests/unit/check.py": "assert True\n\ndef test_x(): pass\n"},
                 "tests/unit/check.py", True, "unit", [("py", "tests/unit/check.py")], [],
                 id="top-level-assert-with-test-runs-pytest"),
    pytest.param({"tests/unit/test_x.py": ""}, "tests/unit/test_x.py", True, "unit",
                 [("py", "tests/unit/test_x.py")], [], id="test-file-unchanged-name"),
    pytest.param({"tests/unit/x_test.py": ""}, "tests/unit/x_test.py", True, "unit",
                 [("py", "tests/unit/x_test.py")], [], id="test-file-unchanged-suffix"),
    pytest.param({"tests/unit/check.py": "def test_x(): pass\n"}, "tests/unit/check.py", True, "unit",
                 [("py", "tests/unit/check.py")], [], id="test-file-unchanged-function"),
    pytest.param({"tests/unit/check.py": "async def test_x(): pass\n"}, "tests/unit/check.py", True, "unit",
                 [("py", "tests/unit/check.py")], [], id="test-file-unchanged-async"),
    pytest.param({"tests/unit/check.py": "class Check:\n    def test_x(self): pass\n"},
                 "tests/unit/check.py", True, "unit", [("py", "tests/unit/check.py")], [],
                 id="test-file-unchanged-method"),
    pytest.param(LAND_HELPERS, "tests", True, "unit", [], [
        ("tests/unit/land_review_cases.py", "helper"), ("tests/unit/landing_cases.py", "helper"),
        ("tests/integration/stub_tmutil.py", "helper")], id="land-helpers-named-unit"),
    pytest.param(LAND_HELPERS, "tests", True, "integration", [], [
        ("tests/unit/land_review_cases.py", "helper"), ("tests/unit/landing_cases.py", "helper"),
        ("tests/integration/stub_tmutil.py", "helper")], id="land-helpers-named-integration"),
    pytest.param({"tools/check.py": "def test_x(): pass\n"}, "tools/check.py", False, "unit",
                 [("py", "tools/check.py")], [], id="non-kind-file-test-functions-pytest"),
    pytest.param({"tools/check.py": "import os\nassert os.sep\n"}, "tools/check.py", False, "unit",
                 [("script", "tools/check.py")], [], id="non-kind-file-top-level-assert-script"),
    pytest.param({"tools/check.py": "import os\n\ndef helper():\n    return os.sep\n"}, "tools/check.py", False, "unit",
                 [], [("tools/check.py", "helper")], id="non-kind-file-neither-no-leg"),
    pytest.param({"tools/check.py": "import os\n\ndef helper():\n    return os.sep\n"}, "tools/check.py", True, "unit",
                 [], [("tools/check.py", "helper")], id="non-kind-owned-helper-no-leg"),
    pytest.param({"tools/check.py": "assert True\n\ndef test_x(): pass\n"}, "tools/check.py", False, "unit",
                 [("py", "tools/check.py")], [], id="non-kind-file-both-pytest"),
])
def test_plan_helper_module(tmp_path, zone_ports, files, rel, owned, group, runs, skipped):
    root = fake_tree(zone_ports.files, tmp_path, files)
    assert plan_tests(root / rel, rel, owned, group, ports=zone_ports) == (runs, skipped)
