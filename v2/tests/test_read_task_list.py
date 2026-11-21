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


GOOD = ("2", '{"subject":"Good", "status":"pending"}')
GOOD_TASK = {"id": "2", "subject": "Good", "status": "pending"}
LONG_ID = "9" * 5000

ROWS = [
    *(pytest.param([("1", '{"id":"1", "subject":"Plan", "status":"' + status + '"}')],
                   [{"id": "1", "subject": "Plan", "status": status}], id=f"known_status_{status}")
      for status in ("pending", "in_progress", "completed")),
    pytest.param([("1", '{"id":"1", "subject":"Plan", "status":"waiting"}')],
                 [{"id": "1", "subject": "Plan", "status": "?"}], id="unknown_status_replaced"),
    pytest.param(None, [], id="missing_folder_is_empty"),
    pytest.param([("x", '{"id":"z", "subject":"Z", "status":"completed"}'),
                  ("10", '{"id":"10", "subject":"Ten", "status":"pending"}'),
                  ("9", '{"id":"9", "subject":"Nine", "status":"pending"}'),
                  ("2", '{"id":"2", "subject":"Two", "status":"pending"}'),
                  ("y", '{"id":"a", "subject":"A", "status":"in_progress"}')],
                 [{"id": "2", "subject": "Two", "status": "pending"},
                  {"id": "9", "subject": "Nine", "status": "pending"},
                  {"id": "10", "subject": "Ten", "status": "pending"},
                  {"id": "a", "subject": "A", "status": "in_progress"},
                  {"id": "z", "subject": "Z", "status": "completed"}], id="numeric_ids_then_non_numeric"),
    pytest.param([("1", "{"), GOOD], [GOOD_TASK], id="invalid_json_skipped"),
    pytest.param([("1", '["not an object"]'), GOOD], [GOOD_TASK], id="non_object_json_skipped"),
    pytest.param([("1", OSError("unreadable")), GOOD], [GOOD_TASK], id="unreadable_file_skipped"),
    # What json.loads raises on deep nesting where it recurses (Python 3.11); raised here so every Python checks it.
    pytest.param([("1", RecursionError("deep nesting")), GOOD], [GOOD_TASK], id="recursion_limit_skipped"),
    pytest.param([("1", '{"id":"1", "status":"pending"}')], [{"id": "1", "subject": "", "status": "pending"}],
                 id="missing_subject_is_empty"),
    pytest.param([("42", '{"subject":"Plan", "status":"completed"}')],
                 [{"id": "42", "subject": "Plan", "status": "completed"}], id="missing_id_is_the_stem"),
    pytest.param([("1", '{"id":"1", "subject":"Plan"}')], [{"id": "1", "subject": "Plan", "status": "?"}],
                 id="missing_status_is_unknown"),
    pytest.param([("a", '{"id":"' + LONG_ID + '", "subject":"Long", "status":"pending"}'),
                  ("3", '{"id":"3", "subject":"Three", "status":"pending"}')],
                 [{"id": "3", "subject": "Three", "status": "pending"},
                  {"id": LONG_ID, "subject": "Long", "status": "pending"}], id="id_too_long_for_int_sorts_last"),
]


@pytest.mark.parametrize(("files", "want"), ROWS)
def test_read_task_list(files, want):
    """files: (stem, text or the exception reading it raises) in the mortar-milestones folder; None: no folder."""
    folders = {} if files is None else {"mortar-milestones": [FakeFile(stem, text) for stem, text in files]}
    assert read_task_list(FakeFolder(folders), "mortar-milestones") == want
