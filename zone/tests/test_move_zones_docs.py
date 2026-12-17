# codechi:test zit
"""A documentation publication advances both zones without a named publishing lane."""
from dan.testing.wujiflow import approved_landing, configured_history


def test_move_zones_docs_publish(flow, tmp_path):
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
    result = history.move_zones(tmp_path, "main", folders, published=None)
    for zone in folders:
        assert result[zone].status == "moved"
        assert history.git.resolve(tmp_path, zone) == tip
