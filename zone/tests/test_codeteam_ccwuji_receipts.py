# codechi:test zit
"""Replay competing receipt renames. Edits outside receipts and dirty folders must survive refusal."""
import json

import pytest
from dan.model.errors import JjError
from dan.model.history import Squash
from dan.testing.wujiflow import approved_landing, configured_history

ROOT = "validation/jin/"
UNIT = ROOT + "tests-unit/"
REF = "refs/wuji/squash/b"


def _body(name, count=40):
    return json.dumps({"check": "t", "run": name, "lines": [f"line {i} of the shared receipt" for i in range(count)]},
                      indent=1) + "\n"


@pytest.mark.parametrize("scenario", ["squash", "rework", "other-file", "origin-only-dir", "dirty-zone-folder"])
def test_receipt_conflicts(flow, tmp_path, scenario):
    multi = scenario in ("origin-only-dir", "dirty-zone-folder")
    original = {"a/file": "a", "b/file": "b"}
    if multi:
        original[".gitattributes"] = "validation/jin/** -diff\n"
        for name in ("R1", "R2"):
            original[UNIT + name + ".json"] = _body(name)
    else:
        original[ROOT + "t/X.json"] = _body("X", 30)
    configured_history(flow, tmp_path, tree=original)
    git, wuji = flow.git, flow.wuji
    folders = {f"zone/{z}": tmp_path / f"zone-{z}" for z in ("a", "b")}
    for z in ("a", "b"):
        wuji.zone_folder(tmp_path, z, folders[f"zone/{z}"])
    z2 = _body("R2").replace("line 1", "LINE 1").replace("line 2", "LINE 2") + "b's zone-tests run\n"
    for z in ("b", "a"):
        request = tmp_path / f"request-{z}"
        wuji.request_folder(tmp_path, z, f"r{z}", request, (z,))
        wuji.widen(request, ("validation",))
        wuji.write(request, f"{z}/file", f"{z} work\n")
        if multi:
            first = "Z1" if z == "b" else "O1"
            wuji.rename(request, UNIT + "R1.json", UNIT + first + ".json", _body("R1") + f"{z}'s run\n")
            dest = "zone-tests/Z2.json" if z == "b" else "zone-tests-validation/O2.json"
            wuji.rename(request, UNIT + "R2.json", ROOT + dest, z2 if z == "b" else _body("R2") + "a's validation run\n")
            if z == "a":
                wuji.write(request, ROOT + "zone-tests/Z2.json", z2)
        else:
            wuji.rename(request, ROOT + "t/X.json", ROOT + f"t/{z.upper()}.json", _body(z.upper(), 30))
        if scenario == "other-file" and z == "b":
            wuji.widen(request, ("a",))
            wuji.write(request, "a/file", "b edits a\n")
        wuji.save(request, (), f"{z} work")
        wuji.join(request)
        if z == "b" and scenario != "squash":
            old = wuji.squash(tmp_path, "b", "review b")
    approved_landing(wuji, tmp_path, wuji.squash(tmp_path, "a", "review a")["commit"])
    wuji.publish(tmp_path, push=False)
    folder = folders["zone/b"]
    dirty = UNIT + "Z1.json"
    if scenario == "dirty-zone-folder":
        wuji.refresh(folder)
        later = tmp_path / "request-b-later"
        wuji.request_folder(tmp_path, "b", "rb-later", later, ("b",))
        wuji.write(later, dirty, _body("R1") + "b's run\njoined receipt\n")
        wuji.save(later, (dirty,), "later receipt")
        wuji.write(folder, dirty, "rewritten receipt\n")
        wuji.join(later)
    else:
        # The zone folder must be at the joined tip for Wuji to pause the replay there.
        wuji.refresh(folder)
        moved = flow.move_zones(tmp_path, "main", folders, approved={}, published="zone/a")
        assert moved["zone/b"].status == "conflicted"
    before = git.resolve(tmp_path, "zone/b")
    if scenario in ("dirty-zone-folder", "other-file"):
        squash_before = git.resolve(tmp_path, REF)
        if scenario == "other-file":
            with pytest.raises(JjError, match="a/file"):
                flow.squash(tmp_path, folder, "main", "zone/b", "review b")
        else:
            assert wuji.folders[folder].edits[dirty] == "rewritten receipt\n"
            assert git.blob(tmp_path, f"zone/b:{dirty}") == (_body("R1") + "b's run\njoined receipt\n").encode()
            with pytest.raises(JjError) as caught:
                flow.rework(tmp_path, folder, "main", "zone/b")
            assert "refresh failed:" in str(caught.value)
            assert "local changes are in the way" in str(caught.value)
            assert caught.value.answer["outcome"] == "conflict"
            assert wuji.folders[folder].edits[dirty] == "rewritten receipt\n"
        assert git.resolve(tmp_path, "zone/b") == before
        assert git.resolve(tmp_path, REF) == squash_before
        return
    if scenario == "squash":
        result = flow.squash(tmp_path, folder, "main", "zone/b", "review b")
    else:
        result = flow.rework(tmp_path, folder, "main", "zone/b")
        assert result.change_id == old["change_id"]
    assert isinstance(result, Squash)
    assert result.conflicted is False
    files = git.tree_names(tmp_path, result.commit_id)
    if multi:
        assert git.blob(tmp_path, f"{result.commit_id}:{UNIT}O1.json") == (_body("R1") + "a's run\n").encode()
        assert git.blob(tmp_path, f"{result.commit_id}:{ROOT}zone-tests-validation/O2.json") == (
            _body("R2") + "a's validation run\n").encode()
        for name in ("Z1.json", "R1.json"):
            assert UNIT + name not in files
    else:
        assert git.blob(tmp_path, f"{result.commit_id}:{ROOT}t/A.json") == _body("A", 30).encode()
        assert ROOT + "t/B.json" not in files
    assert git.blob(tmp_path, f"{result.commit_id}:b/file") == b"b work\n"
    assert git.resolve(tmp_path, "zone/b") != before
    assert git.is_ancestor(tmp_path, "main", "zone/b")
