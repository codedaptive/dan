# codechi:test zut
import pytest

from dan.model.patrol import BranchLeftovers, branch_lines


@pytest.mark.parametrize(
    "leftovers, kwargs, expected",
    [
        pytest.param(
            BranchLeftovers([], [], []),
            dict(heads_remote="origin", mirror_remote="mirror", lane_prefix="lane/", integration="integration"),
            [],
            id="empty",
        ),
        pytest.param(
            BranchLeftovers([], [], [], ["refs/backup/wo/a", "refs/backup/wo/b"]),
            dict(heads_remote="origin", mirror_remote="mirror", lane_prefix="lane/", integration="integration"),
            ["HELD ON PURPOSE (branches): 2 finished work-order backups on mirror kept as recovery copies: "
             "refs/backup/wo/a, refs/backup/wo/b"],
            id="held-only",
        ),
        pytest.param(
            BranchLeftovers([], ["refs/backup/other"], [], ["refs/backup/wo/a"]),
            dict(heads_remote="origin", mirror_remote="none", lane_prefix="lane/", integration="integration"),
            ["HELD ON PURPOSE (branches): 1 finished work-order backups kept as recovery copies: refs/backup/wo/a"],
            id="held-mirror-none-default",
        ),
        pytest.param(
            BranchLeftovers([], ["refs/backup/other"], [], ["refs/backup/wo/a"]),
            dict(heads_remote="origin", mirror_remote="mirror", lane_prefix="lane/", integration="integration",
                 mirror_on=False),
            ["HELD ON PURPOSE (branches): 1 finished work-order backups kept as recovery copies: refs/backup/wo/a"],
            id="held-mirror-explicitly-off",
        ),
        pytest.param(
            BranchLeftovers([], [], [], ["refs/backup/wo/a", "refs/backup/wo/b"]),
            dict(heads_remote="origin", mirror_remote="mirror", lane_prefix="lane/", integration="integration",
                 mirror_on=True),
            ["HELD ON PURPOSE (branches): 2 finished work-order backups on mirror kept as recovery copies: "
             "refs/backup/wo/a, refs/backup/wo/b"],
            id="held-mirror-explicitly-on",
        ),
        pytest.param(
            BranchLeftovers(["local-a"], ["refs/backup/other"], [], ["refs/backup/wo/a"]),
            dict(heads_remote="origin", mirror_remote=None, lane_prefix="lane/", integration="integration"),
            ["BRANCHES: 1 here and 0 on origin outside the rule, 0 not mirrored "
             "(codeteam branch-audit lists them): local-a",
             "BRANCHES: 1 on the backup mirror outside the rule (codeteam branch-audit lists them): refs/backup/other",
             "HELD ON PURPOSE (branches): 1 finished work-order backups on the backup mirror kept as recovery copies: "
             "refs/backup/wo/a"],
            id="held-after-leftovers",
        ),
        pytest.param(
            BranchLeftovers(["local-a"], ["remote-a"], ["unmirrored-a"]),
            dict(heads_remote="origin", mirror_remote="mirror", lane_prefix="lane/", integration="integration"),
            ["BRANCHES: 1 here and 1 on origin outside the rule, 1 not mirrored "
             "(codeteam branch-audit lists them): local-a, remote-a, unmirrored-a"],
            id="heads-local-unmirrored",
        ),
        pytest.param(
            BranchLeftovers([], ["remote-a"], []),
            dict(heads_remote="origin", mirror_remote="mirror", lane_prefix="lane/", integration="integration"),
            ["BRANCHES: 0 here and 1 on origin outside the rule, 0 not mirrored "
             "(codeteam branch-audit lists them): remote-a"],
            id="heads-alone",
        ),
        pytest.param(
            BranchLeftovers(["refs/backup/integration", "local-a"], ["integration", "remote-a"], []),
            dict(heads_remote="origin", mirror_remote="mirror", lane_prefix="lane/", integration="integration"),
            ["BRANCHES: 1 here and 1 on origin outside the rule, 0 not mirrored "
             "(codeteam branch-audit lists them): local-a, remote-a"],
            id="integration-swapped-omitted",
        ),
        pytest.param(
            BranchLeftovers([], ["refs/backup/other"], []),
            dict(heads_remote="origin", mirror_remote="mirror", lane_prefix="lane/", integration="integration"),
            ["BRANCHES: 1 on mirror outside the rule (codeteam branch-audit lists them): refs/backup/other"],
            id="backup",
        ),
        pytest.param(
            BranchLeftovers([], ["refs/backup/other"], []),
            dict(heads_remote="origin", mirror_remote="none", lane_prefix="lane/", integration="integration"),
            [],
            id="backup-mirror-none",
        ),
        pytest.param(
            BranchLeftovers([], ["refs/backup/lane/shared"], []),
            dict(heads_remote="origin", mirror_remote="mirror", lane_prefix="lane/", integration="integration"),
            ["BRANCHES (legacy lane mirrors): 1 refs/backup/lane/* copies from before v5.5, "
             "kept apart from outside the rule: refs/backup/lane/shared"],
            id="legacy",
        ),
        pytest.param(
            BranchLeftovers(
                ["local-a", "integration"],
                ["refs/backup/lane/shared", "remote-a", "refs/backup/integration", "refs/backup/other"],
                ["unmirrored-a"],
            ),
            dict(heads_remote="origin", mirror_remote="mirror", lane_prefix="lane/", integration="integration"),
            [
                "BRANCHES: 1 here and 1 on origin outside the rule, 1 not mirrored "
                "(codeteam branch-audit lists them): local-a, remote-a, unmirrored-a",
                "BRANCHES: 1 on mirror outside the rule (codeteam branch-audit lists them): refs/backup/other",
                "BRANCHES (legacy lane mirrors): 1 refs/backup/lane/* copies from before v5.5, "
                "kept apart from outside the rule: refs/backup/lane/shared",
            ],
            id="all-groups-in-order",
        ),
        pytest.param(
            BranchLeftovers(["a", "b", "c", "d", "e", "f", "g", "h"], [], []),
            dict(heads_remote="origin", mirror_remote="mirror", lane_prefix="lane/", integration="integration"),
            ["BRANCHES: 8 here and 0 on origin outside the rule, 0 not mirrored "
             "(codeteam branch-audit lists them): a, b, c, d, e, f"],
            id="six-entry-cap",
        ),
        pytest.param(
            BranchLeftovers([], [], ["integration"]),
            dict(heads_remote="origin", mirror_remote="mirror", lane_prefix="lane/", integration="integration"),
            ["BRANCHES: 0 here and 0 on origin outside the rule, 1 not mirrored "
             "(codeteam branch-audit lists them): integration"],
            id="unmirrored-integration",
        ),
        pytest.param(
            BranchLeftovers(["integration"], ["refs/backup/integration"], []),
            dict(heads_remote="origin", mirror_remote="mirror", lane_prefix="lane/", integration="integration"),
            [],
            id="integration-only-omitted",
        ),
        pytest.param(
            BranchLeftovers([], ["remote-a", "refs/backup/other"], []),
            dict(heads_remote=None, mirror_remote=None, lane_prefix="lane/", integration="integration"),
            [
                "BRANCHES: 0 here and 1 on origin outside the rule, 0 not mirrored "
                "(codeteam branch-audit lists them): remote-a",
                "BRANCHES: 1 on the backup mirror outside the rule "
                "(codeteam branch-audit lists them): refs/backup/other",
            ],
            id="default-remotes",
        ),
        pytest.param(
            BranchLeftovers(["local-a"], ["remote-a"], ["unmirrored-a"]),
            dict(heads_remote="none", mirror_remote="mirror", lane_prefix="lane/", integration="integration"),
            ["BRANCHES: 1 here outside the rule, 1 not mirrored "
             "(codeteam branch-audit lists them): local-a, unmirrored-a"],
            id="heads-remote-none-here-only",
        ),
        pytest.param(
            BranchLeftovers([], ["remote-a", "refs/backup/other"], []),
            dict(heads_remote="https://user:pw@github.com/o/r.git", mirror_remote="https://tok@host/r",
                 lane_prefix="lane/", integration="integration"),
            [
                "BRANCHES: 0 here and 1 on https://github.com/o/r.git outside the rule, 0 not mirrored "
                "(codeteam branch-audit lists them): remote-a",
                "BRANCHES: 1 on https://host/r outside the rule "
                "(codeteam branch-audit lists them): refs/backup/other",
            ],
            id="remote-credentials-removed",
        ),
    ],
)
def test_branch_lines(leftovers, kwargs, expected):
    assert branch_lines(leftovers, **kwargs) == expected
