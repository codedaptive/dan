from zone_tool.ccjin_widen_call import ccjin_widen_call


def test_ccjin_widen_call_real_jj(jj_workspace, tmp_path, monkeypatch):
    folder, _, jj, _ = jj_workspace
    monkeypatch.setenv("JJ_CONFIG", str(tmp_path / "jj-config.toml"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
    before = jj(folder, "sparse", "list")
    assert not (folder / "docs/b.txt").exists()
    calls = []

    def call(root, words):
        assert root == folder
        calls.append(words)
        if words == ["checks"]:
            return {"checks": [{"id": "docs-test", "covers": ["docs/"]}]}
        assert words == ["run", "docs-test"]
        return {"exit": 0} if (folder / "docs/b.txt").is_file() else {"exit": 1, "error": "not checked out"}

    answer = ccjin_widen_call(call, folder, request=lambda _: True)(folder, ["run", "docs-test"])
    assert answer["exit"] == 0
    assert calls == [["checks"], ["run", "docs-test"]]
    assert jj(folder, "sparse", "list") == before
    assert not (folder / "docs/b.txt").exists()
