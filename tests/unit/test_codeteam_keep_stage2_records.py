# codechi:test zit
from types import SimpleNamespace
import copy
import os
from unittest.mock import patch

from dan.integration.keep_stage2_records import keep_stage2_records


def test_copies_unique_names_drops_missing_and_does_not_mutate(shared_files, tmp_path):
    a = tmp_path / "a" / ".test-record.json"
    b = tmp_path / "b" / ".test-record.json"
    shared_files.ensure_folder(a.parent)
    shared_files.ensure_folder(b.parent)
    shared_files.write_text(a, "first")
    shared_files.write_text(b, "second")
    rows = [{"step": "tests A (a)", "records": [str(a), str(tmp_path / "missing")]},
            {"step": "tests B (b)", "records": [str(b)]}, {"step": "compile"}]
    original = copy.deepcopy(rows)
    kept = keep_stage2_records(tmp_path / "land", "wo", rows, ports=SimpleNamespace(files=shared_files))
    folder = tmp_path / "land" / "stage2-records" / "wo"
    assert kept == [{"step": "tests A (a)", "records": [str(folder / "00-tests-A-a-.test-record.json")]},
                    {"step": "tests B (b)", "records": [str(folder / "01-tests-B-b-.test-record.json")]},
                    {"step": "compile"}]
    assert shared_files.read_text((folder / "00-tests-A-a-.test-record.json")) == "first"
    assert shared_files.read_text((folder / "01-tests-B-b-.test-record.json")) == "second"
    assert rows == original


def test_copy_error_preserves_row_and_reports_error(shared_files, tmp_path):
    source = tmp_path / "source.json"
    shared_files.write_text(source, "test")
    rows = [{"step": "tests A", "records": [str(source)]}]
    with patch.object(shared_files, "copy_metadata_and_bytes", side_effect=OSError("disk full")):
        kept = keep_stage2_records(tmp_path / "land", "wo", rows, ports=SimpleNamespace(files=shared_files))
    assert kept == [{"step": "tests A", "records": [str(source)], "records_error": "OSError: disk full"}]
    assert rows == [{"step": "tests A", "records": [str(source)]}]


def test_same_file_is_not_copied_onto_itself(shared_files, tmp_path):
    folder = tmp_path / "stage2-records" / "wo"
    shared_files.ensure_folder(folder)
    source = folder / "00-tests-A-.test-record.json"
    shared_files.write_text(source, "kept")
    rows = [{"step": "tests A", "records": [str(source)]}]
    assert keep_stage2_records(tmp_path, "wo", rows, ports=SimpleNamespace(files=shared_files)) == rows
    assert shared_files.read_text(source) == "kept"


def test_keeps_newest_200_folders_but_never_removes_current(shared_files, tmp_path):
    folder = tmp_path / "stage2-records"
    shared_files.ensure_folder(folder)
    for i in range(201):
        old = folder / f"old-{i:03d}"
        shared_files.ensure_folder(old)
        shared_files.set_times(old, (1000 + i, 1000 + i))
    current = folder / "current"
    shared_files.ensure_folder(current)
    shared_files.set_times(current, (1, 1))
    source = tmp_path / "source.json"
    shared_files.write_text(source, "data")
    keep_stage2_records(tmp_path, "current", [{"step": "tests A", "records": [str(source)]}], ports=SimpleNamespace(files=shared_files))
    assert shared_files.exists(current)
    assert len(list(shared_files.entries(folder))) == 200
    assert not shared_files.exists((folder / "old-000"))
