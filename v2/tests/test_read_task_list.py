import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.deck.read_task_list import read_task_list


class FakeFile:
    def __init__(self, stem, text):
        self.stem = stem
        self.text = text

    def read_text(self):
        if isinstance(self.text, Exception):
            raise self.text
        return self.text


class FakeFolder:
    def __init__(self, folders):
        self.folders = folders

    def __truediv__(self, name):
        return FakeList(self.folders.get(name))


class FakeList:
    def __init__(self, files):
        self.files = files

    def is_dir(self):
        return self.files is not None

    def glob(self, pattern):
        assert pattern == "*.json"
        return self.files


def root_with(*files):
    return FakeFolder({"mortar-milestones": list(files)})


@pytest.mark.parametrize("status", ["pending", "in_progress", "completed"])
def test_reader_preserves_known_status(status):
    root = root_with(FakeFile("1", '{"id":"1", "subject":"Plan", "status":"' + status + '"}'))
    assert read_task_list(root, "mortar-milestones") == [{"id": "1", "subject": "Plan", "status": status}]


def test_reader_replaces_unknown_status():
    root = root_with(FakeFile("1", '{"id":"1", "subject":"Plan", "status":"waiting"}'))
    assert read_task_list(root, "mortar-milestones") == [{"id": "1", "subject": "Plan", "status": "?"}]


def test_reader_missing_folder_is_empty():
    assert read_task_list(FakeFolder({}), "mortar-milestones") == []


def test_reader_orders_numeric_ids_then_non_numeric_ids():
    root = root_with(
        FakeFile("x", '{"id":"z", "subject":"Z", "status":"completed"}'),
        FakeFile("10", '{"id":"10", "subject":"Ten", "status":"pending"}'),
        FakeFile("9", '{"id":"9", "subject":"Nine", "status":"pending"}'),
        FakeFile("2", '{"id":"2", "subject":"Two", "status":"pending"}'),
        FakeFile("y", '{"id":"a", "subject":"A", "status":"in_progress"}'),
    )
    assert read_task_list(root, "mortar-milestones") == [
        {"id": "2", "subject": "Two", "status": "pending"},
        {"id": "9", "subject": "Nine", "status": "pending"},
        {"id": "10", "subject": "Ten", "status": "pending"},
        {"id": "a", "subject": "A", "status": "in_progress"},
        {"id": "z", "subject": "Z", "status": "completed"},
    ]


def test_reader_skips_invalid_json():
    root = root_with(FakeFile("1", "{"), FakeFile("2", '{"subject":"Good", "status":"pending"}'))
    assert read_task_list(root, "mortar-milestones") == [{"id": "2", "subject": "Good", "status": "pending"}]


def test_reader_skips_non_object_json():
    root = root_with(FakeFile("1", '["not an object"]'), FakeFile("2", '{"subject":"Good", "status":"pending"}'))
    assert read_task_list(root, "mortar-milestones") == [{"id": "2", "subject": "Good", "status": "pending"}]


def test_reader_skips_file_that_cannot_be_read():
    root = root_with(FakeFile("1", OSError("unreadable")), FakeFile("2", '{"subject":"Good", "status":"pending"}'))
    assert read_task_list(root, "mortar-milestones") == [{"id": "2", "subject": "Good", "status": "pending"}]


def test_reader_defaults_missing_subject_to_empty():
    root = root_with(FakeFile("1", '{"id":"1", "status":"pending"}'))
    assert read_task_list(root, "mortar-milestones") == [{"id": "1", "subject": "", "status": "pending"}]


def test_reader_defaults_missing_id_to_stem():
    root = root_with(FakeFile("42", '{"subject":"Plan", "status":"completed"}'))
    assert read_task_list(root, "mortar-milestones") == [{"id": "42", "subject": "Plan", "status": "completed"}]


def test_reader_defaults_missing_status_to_unknown():
    root = root_with(FakeFile("1", '{"id":"1", "subject":"Plan"}'))
    assert read_task_list(root, "mortar-milestones") == [{"id": "1", "subject": "Plan", "status": "?"}]


def test_reader_skips_a_file_that_hits_the_recursion_limit():
    # What json.loads raises on deep nesting where it recurses (Python 3.11); raised here so every Python checks it.
    root = root_with(FakeFile("1", RecursionError("deep nesting")),
                     FakeFile("2", '{"subject":"Good", "status":"pending"}'))
    assert read_task_list(root, "mortar-milestones") == [{"id": "2", "subject": "Good", "status": "pending"}]


def test_reader_sorts_an_id_too_long_for_int_after_the_numbered_ids():
    long_id = "9" * 5000
    root = root_with(
        FakeFile("a", '{"id":"' + long_id + '", "subject":"Long", "status":"pending"}'),
        FakeFile("3", '{"id":"3", "subject":"Three", "status":"pending"}'),
    )
    assert read_task_list(root, "mortar-milestones") == [
        {"id": "3", "subject": "Three", "status": "pending"},
        {"id": long_id, "subject": "Long", "status": "pending"},
    ]
