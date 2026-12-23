# codechi:test zut
from types import SimpleNamespace

import pytest

from dan.integration.keep_stage2_records import STAGE2_RECORDS_KEPT, keep_stage2_records


def _seed(files, root, names, start):
    for index, name in enumerate(names):
        path = root / name
        files.ensure_folder(path)
        files.set_times(path, (start + index, start + index))


@pytest.mark.parametrize(
    "template,key,other",
    [
        ("g7-{:010x}", "g7-abcdef0123",
         ("batch-0000000000", "batch-0000000001", "batch-0000000002",
          "request-000", "request-001", "request-002")),
        ("batch-{:010x}", "batch-abcdef0123",
         ("g7-0000000000", "g7-0000000001", "g7-0000000002",
          "request-000", "request-001", "request-002")),
        ("request-{:03}", "g7-evidence-kept",
         ("g7-0000000000", "g7-0000000001", "g7-0000000002",
          "batch-0000000000", "batch-0000000001", "batch-0000000002")),
    ],
    ids=("g7", "batch", "per-request"),
)
def test_keep_stage2_records_per_family(shared_files, tmp_path, template, key, other):
    root = tmp_path / "stage2-records"
    family = [template.format(i) for i in range(STAGE2_RECORDS_KEPT)]
    _seed(shared_files, root, other, 1)
    _seed(shared_files, root, family, 100)
    _seed(shared_files, root, [key], 1000)

    keep_stage2_records(tmp_path, key, [], ports=SimpleNamespace(files=shared_files))

    remaining = {path.name for path in shared_files.entries(root)}
    assert remaining.intersection(other) == set(other)
    assert key in remaining
    assert family[0] not in remaining
    assert len(remaining.intersection(family) | {key}) == 200
    assert remaining == set(family[1:]) | {key} | set(other)
