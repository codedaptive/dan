# codechi:test zit
"""Request state visible to join, release, selective save and after-publish."""
import pytest
from dan.model.history import JoinResult, MergeCheck
from dan.testing.wujiflow import saved_request


@pytest.mark.parametrize("scenario", ["joined", "moved", "conflicted"])
def test_join(history, tmp_path, scenario):
    wuji = history.wuji
    folder = saved_request(wuji, tmp_path, "r1", "a/file", "request work\n")
    saved = wuji.folders[folder].tip
    if scenario != "joined":
        path = "a/other" if scenario == "moved" else "a/file"
        wuji.join(saved_request(wuji, tmp_path, "r2", path, "other work\n"))
    before = wuji.zones["a"]
    conflicts = {saved: ("a/file",)} if scenario == "conflicted" else {}
    assert history.join(tmp_path, folder, "@-", "zone/a") == JoinResult(scenario, conflicts)
    assert wuji.zones["a"] == (saved if scenario == "joined" else before)


@pytest.mark.parametrize("operation", ["join", "release"])
def test_partner(history, tmp_path, operation):
    wuji = history.wuji
    wuji.join(saved_request(wuji, tmp_path, "b1", "b/partner", "partner\n", zone="b"))
    request = saved_request(wuji, tmp_path, "r1", "a/file", "own work\n", partners=("b",))
    if operation == "release":
        assert history.release_folder(request).outcome == "released"
        released = history.release_folder(request)
        assert released.outcome == "not-on-partners"
        assert released.base is None and released.source is None and released.target is None
    else:
        assert history.join(tmp_path, request, "r1", "zone/a", with_=("b",)) == JoinResult("joined", {})
        assert wuji.trees[wuji.zones["a"]]["a/file"] == "own work\n"


def test_save_paths(history, tmp_path):
    wuji = history.wuji
    request, path = tmp_path / "request", "validation/file"
    wuji.request_folder(tmp_path, "a", "r1", request, ("a",))
    wuji.widen(request, ("validation",))
    wuji.write(request, path, "validation work\n")
    assert history.save_paths(request, (path,), "save validation") == ((path, "modified"),)
    assert wuji.trees[wuji.folders[request].tip][path] == "validation work\n"
    assert history.save_paths(request, (path,), "save validation") == ()


def test_move_zones_busy(history, tmp_path):
    wuji = history.wuji
    wuji.join(saved_request(wuji, tmp_path, "r1", "a/file", "request work\n"))
    folders = {"zone/a": tmp_path / "zone-a"}
    wuji.zone_folder(tmp_path, "a", folders["zone/a"])
    squash = wuji.squash(tmp_path, "a", "review a")["commit"]
    wuji.add_evidence(tmp_path, "approval", squash)
    landed = wuji.land(tmp_path, squash)["integration"]
    wuji.add_evidence(tmp_path, "g7-passed", landed)
    wuji.publish(tmp_path, push=False)
    before = history.clock.now()
    wuji.held.add("land")
    assert history.move_zones(tmp_path, "main", folders, published="zone/a")["zone/a"].status == "later"
    assert wuji.origin == landed
    wuji.held.clear()
    assert history.move_zones(tmp_path, "main", folders, published="zone/a")["zone/a"].status == "moved"
    assert history.clock.now() == before


@pytest.mark.parametrize("scenario", ["clean", "conflict", "partner-clean", "partner-conflict"])
def test_would_merge(history, tmp_path, scenario):
    wuji = history.wuji
    wuji.join(saved_request(wuji, tmp_path, "r1", "a/file", "own work"))
    commit = wuji.squash(tmp_path, "a", "review a")["commit"]
    partners = ()
    if scenario != "clean":
        path = "b/file" if scenario == "partner-clean" else "a/file"
        wuji.join(saved_request(wuji, tmp_path, "r2", path, "other work", zone="b"))
        partner = wuji.squash(tmp_path, "b", "review b")["commit"]
        if scenario == "conflict":
            wuji.add_evidence(tmp_path, "approval", partner)
            landed = wuji.land(tmp_path, partner)["integration"]
            wuji.add_evidence(tmp_path, "g7-passed", landed)
            wuji.publish(tmp_path, push=False)
        else:
            partners = (partner,)
    before = wuji.integration
    expected = MergeCheck(False, ("a/file",)) if scenario.endswith("conflict") else MergeCheck(True, ())
    assert history.would_merge(tmp_path, "integration", commit, "review a", partners=partners) == expected
    assert wuji.integration == before
