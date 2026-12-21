# codechi:test zit
import json


def test_initialize_replace_preserves_config(config_history):
    w, repo, files = config_history
    w.initialize(
        repo, "main", "integration", {"a": ["a"]},
        root_files=("jin.toml",), build_dirs=("target",),
    )
    path = repo / ".git" / "wuji" / "config.json"
    config = json.loads(files.read_text(path))
    config["cap_bytes"] = 5242880
    config["floor_bytes"] = 10000000000
    config["receipts"] = ["validation/jin/**", ".jin/**"]
    files.write_text(path, json.dumps(config))

    answer = w.initialize(
        repo, "main", "integration", {"a": ["a"], "b": ["b"]},
        root_files=("jin.toml",), build_dirs=("target",), replace=True,
    )
    assert answer["outcome"] == "replaced"
    config = json.loads(files.read_text(path))
    assert config["origin_branch"] == "main"
    assert config["integration_branch"] == "integration"
    assert config["remote"] == "origin"
    assert config["zones"] == {"a": {"paths": ["a"]}, "b": {"paths": ["b"]}}
    assert config["root_files"] == ["jin.toml"]
    assert config["build_dirs"] == ["target"]
    assert config["evidence"] == {
        "land": ["approval"],
        "publish": ["ccjin-proven|g7-passed|comments-only|g7-no-new-failure"],
        "hotfix": ["hotfix-tested"],
    }
    assert config["cap_bytes"] == 5242880
    assert config["floor_bytes"] == 10000000000
    assert config["receipts"] == ["validation/jin/**", ".jin/**"]
