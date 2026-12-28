# codechi:test zit
import pytest


@pytest.mark.parametrize("case, expected, exit_code", [
    pytest.param("partner-commit", ["overlap", "z", "a"], 0, id="partner-commit"),
    pytest.param("partner-merge", ["overlap", "z", "a"], 0, id="partner-merge"),
    pytest.param("several-values", ["own"], 0, id="several-values"),
    pytest.param("partner-only", None, 2, id="partner-only"),
    pytest.param("plain-only", None, 2, id="plain-only"),
    pytest.param("two-untrailered", None, 2, id="two-untrailered"),
    pytest.param("rename", ["new", "old"], 0, id="rename"),
    pytest.param("add-then-delete", ["keep", "tmp"], 0, id="add-then-delete"),
    pytest.param("no-commits", [], 0, id="no-commits"),
])
def test_plan_check_own_commits(plan_repo, plan_setup, case, expected, exit_code):
    git, commit, tree = plan_repo.git, plan_repo.commit, plan_repo.tree
    planning, team, record, out, err = plan_setup
    if case == "partner-merge":
        git("checkout", "-b", "partner")
        commit(["partner"], "partner", ["rwt-other"])
        git("checkout", "develop")
    if case in ("partner-commit", "partner-merge"):
        commit(["overlap", "z"], "first", ["rwt-job"])
        commit(["overlap", "a"], "second", ["rwt-job"])
    if case in ("partner-commit", "partner-only"):
        commit(["partner"], "partner", ["rwt-other"])
    elif case == "partner-merge":
        git("merge", "--no-ff", "partner", "-m", "merge partner")
    elif case == "several-values":
        commit(["own"], "own", ["rwt-other", "rwt-job"])
    elif case == "plain-only":
        commit(["plain"], "plain", [])
    elif case == "two-untrailered":
        commit(["partner"], "partner", ["rwt-other"])
        commit(["plain"], "plain", [])
    elif case == "rename":
        commit(["old"], "old", [])
        git("branch", "-f", "zone/cli", "HEAD")
        git("mv", "old", "new")
        git("commit", "-m", "move", "-m", "Wuji-Request: rwt-job")
    elif case == "add-then-delete":
        commit(["tmp", "keep"], "add", ["rwt-job"])
        git("rm", "tmp")
        git("commit", "-m", "drop", "-m", "Wuji-Request: rwt-job")

    assert planning.plan_check(team, "job") == exit_code
    if exit_code == 2:
        shas = git("rev-list", "--reverse", f"{plan_repo.base}..HEAD").splitlines()
        assert err.getvalue() == ("plan-check job: HEAD has no commit with Wuji-Request: rwt-job; "
                                  f"commits without it: {' '.join(sha[:12] for sha in shas)}\n")
        planning.plan_findings.assert_not_called()
        planning.plan_walls.assert_not_called()
    else:
        assert err.getvalue() == ""
        planning.plan_findings.assert_called_once_with(expected, None, str(tree))
        planning.plan_walls.assert_called_once_with(team, record, expected)
        if case == "no-commits":
            assert out.getvalue() == "plan-check job: every changed file is in the plan (0 files)\n"
