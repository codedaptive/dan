import pytest

from test_codeteam_jj import FakeRunner, configured_environment, fake_lock, jj, jj_event, opts


@pytest.mark.parametrize("zone, revisions", [
    pytest.param("zone", ["-r", "zone"], id="one-revision"),
    pytest.param(["aaaa", "bbbb", "cccc"], ["-r", "aaaa", "-r", "bbbb", "-r", "cccc"], id="merge-parents"),
])
def test_add_request_folder(jj, tmp_path, zone, revisions):
    (tmp_path / ".jj").mkdir()
    folder, zone_folder = tmp_path / "folder", tmp_path / "zone-folder"
    events = []
    fake = FakeRunner(events=events)
    jj.add_request_folder(tmp_path, zone_folder, folder, "name", zone, ["src", "lib"],
                          **opts(tmp_path, fake, lock=fake_lock(events)))
    lock = tmp_path / ".jj" / "codeteam-folder-add.lock"
    assert events == [
        jj_event(tmp_path, "--version"),
        ("enter", lock),
        jj_event(zone_folder, "workspace", "add", str(folder), "--name", "name", *revisions,
                 "--sparse-patterns", "empty"),
        jj_event(folder, "sparse", "set", "--add", "src", "--add", "lib"),
        ("exit", lock),
    ]
