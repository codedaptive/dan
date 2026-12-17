# codechi:test zit
"""A generated crossing depends on the request's own edits since its recorded base."""
import json
import pytest


@pytest.mark.parametrize("scenario,exit_code", [
    pytest.param("committed", 0, id="committed"),
    pytest.param("untracked", 0, id="untracked"),
    pytest.param("unedited", 2, id="unedited"),
    pytest.param("zone-moved", 2, id="zone-moved"),
    pytest.param("base-joined", 2, id="base-joined"),
    pytest.param("base-own", 0, id="base-own"),
    pytest.param("no-base", 0, id="no-base"),
    pytest.param("bad-base", 2, id="bad-base"),
    pytest.param("unnamed-base", 2, id="unnamed-base"),
    pytest.param("partner-merge", 2, id="partner-merge"),
    pytest.param("no-record", 2, id="no-record"),
    pytest.param("absent-history", 0, id="absent-history"),
    pytest.param("old-record", 2, id="old-record"),
])
def test_pretool_ccwuji_generated_writes(request_tree, scenario, exit_code):
    tree = request_tree
    git, repo, work = tree.git, tree.repo, tree.work
    files, record = tree.files, tree.record
    if scenario in ("zone-moved", "base-joined", "base-own", "no-base", "bad-base", "unnamed-base"):
        git.working(repo).files["zone/schema.json"] = b"zone edit\n"
        boundary = tree.commit(repo, "zone edit")
        if scenario != "zone-moved":
            git.reset(work, boundary)
            own_path = "zone/schema.json" if scenario in ("base-own", "bad-base", "unnamed-base") else "notes.txt"
            tree.change(own_path, "request edit\n")
            tree.commit(work, "request edit")
            git.update_ref(repo, "refs/heads/zone/zone", tree.base)
            data = json.loads(files.read_text(record))
            if scenario == "no-base":
                del data["base"]
            else:
                data["base"] = {"bad-base": "bad", "unnamed-base": "0" * 40}.get(scenario, boundary)
            files.write(record, json.dumps(data))
    elif scenario == "partner-merge":
        git.create_branch(repo, "partner", tree.base)
        git.checkout(repo, "partner")
        git.working(repo).files["zone/schema.json"] = b"partner edit\n"
        tree.commit(repo, "partner edit")
        git.commit(work, "request", allow_empty=True)
        git.merge(work, "partner")
        assert len(git.log(work, limit=1)[0].parents) == 2
    elif scenario == "untracked":
        tree.change("zone/new.json", "new input\n")
    elif scenario in ("committed", "no-record", "absent-history", "old-record"):
        tree.change("zone/schema.json", "request edit\n")
        if scenario in ("committed", "old-record"):
            tree.commit(work, "request edit")
    if scenario == "no-record":
        files.remove(record)
    if scenario == "absent-history":
        files.write(tree.manifest, '[land]\ngenerated = { "other/Generated.swift" = ["zone/*.json"] }\n')
    if scenario == "old-record":
        files.move_atomic(record, record.with_name("mortar-folder.json"))
    path = tree.root / "other/Generated.swift"
    payload = {"tool_name": "Write", "tool_input": {"file_path": str(path)}, "cwd": work}
    result = tree.event("pretool", payload)
    assert result.returncode == exit_code
    if exit_code:
        assert str(path) in result.stderr
    else:
        assert result.stderr == ""

