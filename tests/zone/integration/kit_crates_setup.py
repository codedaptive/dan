import json
import os
import subprocess

from dan.paths.env_name import env_name


def _clean_env():
    return {name: value for name, value in os.environ.items()
            if not name.startswith((env_name("CODETEAM_ZONE").removesuffix("ZONE"), "MAPPED_", "ZONE_", "MAKE", "GIT_"))
            and name not in ("MFLAGS", "GROUP", "PYTEST_ARGS", "PYTEST_ADDOPTS", "SWIFT_TEST_ARGS", "CARGO_TEST_ARGS")}


def _seed_repo(repo, env, nested, tracked):
    repo.mkdir()
    files = ["KIT/Package.swift"]
    if nested:
        files += ["KIT/rust/Cargo.toml", "KIT/rust/schema-migrations/tests/integration/main.rs"]
        if tracked:
            files.append("KIT/rust/schema-migrations/Cargo.toml")
    for name in files:
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("fixture\n")
    subprocess.run(["git", "init", "-q", str(repo)], env=env, check=True)
    subprocess.run(["git", "-C", str(repo), "add", "-f", "--", *files], env=env, check=True)
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                    "commit", "-q", "-m", "initial"], env=env, check=True)
    if nested and not tracked:
        (repo / "KIT/rust/schema-migrations/Cargo.toml").write_text("fixture\n")


def _seed_queue(root, tmp_path, repo, env, mode, tickets):
    queue = tmp_path / "queue"
    queue.mkdir()
    env[env_name("CODETEAM_QUEUE_DIR")] = str(queue)
    env["REAL_WAIT"] = "1"
    for ticket in tickets:
        if ticket.isdigit():
            continue
        parent = ticket.endswith("003")
        state = "queued" if (mode in ("parent-queued-child-fail", "parent-queued-child-submit-fail") and parent or
                             mode == "parent-pass-child-queued" and not parent) else "done"
        code = 1 if (mode == "parent-fail" or mode == "parent-queued-child-fail" and not parent) else 0
        job = {"ticket": ticket, "kind": "run", "class": "dev", "state": state, "submitted": 1,
               "key": "k", "command": [], "worktree": str(repo), "test_flags": [], "record": None,
               "exit": code, "tool": str(root / "bin/zone-tool"), "env": {}}
        (queue / f"{ticket}.json").write_text(json.dumps(job))
