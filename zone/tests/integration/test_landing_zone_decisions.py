# codechi:test zit
"""Zone wall, record and union rules on an in-memory worktree."""

import json
from pathlib import Path
from types import SimpleNamespace
from dan.landing.hook.attributes import install_union_logs
from dan.landing.landing.outcomes import records_pass
from dan.landing.reach.paths import in_zone
from dan.testing.landing_folders import memory


def test_zone_decisions(subtests):
    ports = memory()
    W = Path("/tree")

    def t(label, cond, detail=""):
        with subtests.test(label):
            assert cond, detail

    print("== walls ask about the landing's own zone (#1885)")
    team = SimpleNamespace(zones={"data": ["."], "training": ["."], "A": ["pkg/A"]})
    t("a file in two whole-repo zones is inside the second one too", in_zone(team, "x.py", "training"))
    t("a file outside a path zone is outside it", not in_zone(team, "x.py", "A"))

    print("== a step whose zone-test records all passed passes (#1981)")
    rec = W / ".test-record-1.json"
    ports.files.write_text(rec, json.dumps({"result": "PASS"}))
    out = f"lines\nzone-test: PASS (exit 0); record {rec}\n"
    t("named PASS records count as a pass", records_pass(ports, out))
    rec2 = W / ".test-record-2.json"
    ports.files.write_text(rec2, json.dumps({"result": "PASS"}))
    t(
        "a killed job after a PASS record fails",
        records_pass(ports, out + f"zone-test: FAIL (exit -9, killed by SIGKILL); record {rec2}\n") is False,
    )
    t(
        "a cancelled job after a PASS record fails",
        records_pass(ports, out + f"zone-test: FAIL (exit unknown, cancelled); record {rec2}\n") is False,
    )
    t(
        "a timed-out job after a PASS record fails",
        records_pass(ports, out + f"zone-test: TIMEOUT (exit 124); record {rec2}\n") is False,
    )
    rec3 = W / ".test-record-3.json"
    ports.files.write_text(rec3, json.dumps({"result": "NO TESTS"}))
    t(
        "a NO TESTS run before a PASS record passes",
        records_pass(ports, f"zone-test: NO TESTS (exit 0); record {rec3}\n" + out) is True,
    )
    rec4 = W / ".test-record-4.json"
    ports.files.write_text(rec4, json.dumps({"result": "FAIL"}))
    t(
        "a NO TESTS summary whose record says FAIL fails",
        records_pass(ports, f"zone-test: NO TESTS (exit 0); record {rec4}\n") is False,
    )
    t(
        "a FAIL answered from its record before a PASS record fails",
        records_pass(ports, f"zone-test: FAIL (exit 1); answered from record {rec2}\n" + out) is False,
    )
    t(
        "a timed-out job before a PASS record fails",
        records_pass(ports, f"zone-test: TIMEOUT (exit 124); record {rec2}\n" + out) is False,
    )
    ports.files.write_text(rec, json.dumps({"result": "FAIL"}))
    t("a record that says FAIL does not", not records_pass(ports, out))
    t("output naming no record does not", not records_pass(ports, "FAIL something\n"))
    ports.files.write_text(rec, json.dumps({"result": "PASS"}))
    t(
        "a step with any output after its last record does not (Kong F-4)",
        not records_pass(ports, out + "some later command's silent output\n"),
    )
    t(
        "a step that failed after its last record does not (Kong F-1)",
        not records_pass(ports, out + "make: *** [zone-test-one] Error 2\n"),
    )

    print("== the union-log block keeps a team's own rules (#1891)")
    common = W / "git"
    ports.files.ensure_folder(common / "info")
    ports.files.write_text(common / "info" / "attributes", "*.png binary\n")
    install_union_logs(ports, common)
    f = common / "info" / "attributes"
    ports.files.write_text(f, ports.files.read_text(f) + "NOTES.md merge=union\n")
    install_union_logs(ports, common)
    txt = ports.files.read_text(f)
    t(
        "a team's own union rule after codeteam's block stays",
        "NOTES.md merge=union" in txt and "*.png binary" in txt,
        txt,
    )
    t(
        "codeteam's block is written once, without RULINGS.md or DECISIONS.md",
        txt.splitlines().count("CHANGELOG.md merge=union") == 1
        and "RULINGS.md" not in txt
        and "DECISIONS.md" not in txt,
        txt,
    )
