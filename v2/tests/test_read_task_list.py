# codechi:test rit
from dan.testing import scheduler as loop
import pytest

from dan.deck.collect.read_task_list import read_task_list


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
    folder = loop.root / "mortar-milestones"
    for stem, text in files or []:
        path = folder / f"{stem}.json"
        if isinstance(text, OSError):
            loop.files.ensure_folder(path)
        elif isinstance(text, RecursionError):
            loop.write(path, "[]")
            read = loop.files.read_text

            def nested(p, *, bad=path, error=text):
                if p == bad:
                    raise error
                return read(p)

            loop.files.read_text = nested
        else:
            loop.write(path, text)
    assert read_task_list(loop.machine, loop.root, "mortar-milestones") == want
