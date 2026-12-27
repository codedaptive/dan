# codechi:test rit
"""Task reports need only a view, a task root, file metadata and a timestamp."""
import json

from dan.lists.exception_lines import exception_lines
from dan.lists.list_ids import list_ids
from dan.lists.milestone_lines import milestone_lines
from dan.lists.read_lists import read_lists
from dan.model.team import TeamView


def test_task_files(tmp_path, team_inputs):
    _, _, ports = team_inputs(tmp_path, env={"HOME": str(tmp_path)})
    files, root = ports.files, ports.tasks
    tasks = root / "p-a"
    files.ensure_folder(tasks)
    for name, value in (("bad.json", "{"), ("deep.json", "[" * 3000), ("array.json", "[]"), ("other", "{}")):
        files.write_text(tasks / name, value)
    files.ensure_folder(tasks / "unreadable.json")
    files.write_text(tasks / "2.json", json.dumps({"subject": "M2: ship", "status": "in_progress", "blockedBy": [1]}))
    assert read_lists(["p-a", "missing"], files, root) == {
        "p-a": [{"id": "2", "subject": "M2: ship", "description": "", "status": "in_progress",
                 "blockedBy": ["1"], "mtime": ports.clock.now()}], "missing": []}


def test_reports(tmp_path, team_inputs):
    _, _, ports = team_inputs(tmp_path, env={"HOME": str(tmp_path)})
    files, root = ports.files, ports.tasks
    view = TeamView("p", {"status_lists": True, "lists_stale_h": 1}, {"a": "p-a", "b": "p-a"})
    assert list_ids(view) == ["p-a"]
    files.ensure_folder(root / "p-a")
    files.write_text(root / "p-a/7.json", '{"subject":"M9: ship","status":"in_progress"}')
    ports.clock.sleep(3601)
    assert exception_lines(view, ports.clock.now(), files, root) == [
        "LISTS: p-a#7 in progress, unchanged for over 1 h: M9: ship"]
    assert milestone_lines(view, ports.clock.now(), files, root) == ["M9: 0 open, 1 in progress, 0 done, 1 stalled"]
    assert list_ids(TeamView("p", {"status_lists": "true"}, view.seat_lists)) == []
