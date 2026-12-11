"""Sparse request paths: saved records and the folder adapter receive the expanded, deduplicated paths."""

import sys

import pytest


@pytest.mark.parametrize(
    ("own", "expected"),
    [
        pytest.param(
            ["feature/z.py", "shared.lock", "feature/*.py"],
            ["feature/z.py", "shared.lock", "feature/a.py", "deps/lib", "deps/tools", "root-a.lock", "root-z.lock"],
            id="override",
        ),
        pytest.param(
            None,
            ["default/app", "deps/lib", "deps/tools", "shared.lock", "root-a.lock", "root-z.lock"],
            id="default",
        ),
        pytest.param(
            [],
            ["default/app", "deps/lib", "deps/tools", "shared.lock", "root-a.lock", "root-z.lock"],
            id="empty",
        ),
    ],
)
def test_cut_sparse_paths(sparse_paths, own, expected):
    case = sparse_paths
    case.cl.wo_cut_folder(case.team, "app", "ticket", own)
    assert case.team.save_wo.call_args.args[0]["paths"] == expected
    assert case.add.call_args.args[5] == expected


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", *sys.argv[1:]]))
