# codechi:test zit
import pytest

from dan.testing.wujiflow import approved_landing, configured_history


@pytest.mark.parametrize("published, busy, statuses", [
    ("zone/a", False, {"zone/a": "moved", "zone/b": "moved"}),
    (None, False, {"zone/a": "refused", "zone/b": "moved"}),
    (None, True, {"zone/a": "later", "zone/b": "later"}),
], ids=["named", "unnamed", "unnamed-busy"])
def test_move_zones_publish(flow, tmp_path, published, busy, statuses):
    history = configured_history(flow, tmp_path, tree={"docs/file": "before", "a/file": "a", "b/file": "b"})
    wuji = history.wuji
    folders = {f"zone/{zone}": tmp_path / f"zone-{zone}" for zone in ("a", "b")}
    for zone, folder in folders.items():
        wuji.zone_folder(tmp_path, zone.removeprefix("zone/"), folder)
    request = tmp_path / "docs-request"
    wuji.request_folder(tmp_path, "a", "docs-r1", request, ("docs",))
    wuji.write(request, "docs/file", "documentation update\n")
    wuji.save(request, ("docs/file",), "docs update")
    wuji.join(request)
    squash = wuji.squash(tmp_path, "a", "docs update")
    tip = approved_landing(wuji, tmp_path, squash["commit"])
    wuji.publish(tmp_path, push=False)
    if busy:
        wuji.held.add("land")
    result = history.move_zones(tmp_path, "main", folders, published=published)
    assert {zone: move.status for zone, move in result.items()} == statuses
    for zone, status in statuses.items():
        assert (history.git.resolve(tmp_path, zone) == tip) == (status == "moved")
    if statuses["zone/a"] == "refused":
        assert result["zone/a"].error == f"zone a's squash {squash['commit']} is on origin: name it as the published zone"
