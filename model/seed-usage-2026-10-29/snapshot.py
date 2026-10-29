"""Save every team-moot worktree's uncommitted work (tracked edits and untracked files,
.gitignore respected) to a snap/ branch, without touching the worktree, its index or HEAD.
2026-10-22 23:35, after the unclean stop."""
import json, os, subprocess, tempfile
# git-lfs lives in /opt/homebrew/bin; without it `git add` fails and the snapshot is empty.
os.environ["PATH"] = "/opt/homebrew/bin:/usr/local/bin:" + os.environ.get("PATH", "")
R = "/Users/bob/devlop/team-moot"
rows = json.load(open("/Users/bob/devlop/codeteam/scratchpad/usage/inventory.json"))
out = []
for x in rows:
    if not (x["tracked"] or x["untracked"]):
        continue
    p = os.path.join(R, x["path"])
    name = "snap/halt-20261022/" + x["path"].replace("workcrews/", "").replace("/requests/requests/", "/").replace("/requests/", "/").replace("/", "-")
    with tempfile.NamedTemporaryFile(delete=False) as f:
        idx = f.name
    os.unlink(idx)
    env = {**os.environ, "GIT_INDEX_FILE": idx}
    run = lambda *a, **k: subprocess.run(["git", "-C", p, *a], capture_output=True, text=True, env=env, **k)
    try:
        head = run("rev-parse", "HEAD").stdout.strip()
        run("read-tree", head)
        r = run("add", "-A", ".")
        if r.returncode:
            raise RuntimeError("git add: " + r.stderr[-300:])
        tree = run("write-tree").stdout.strip()
        if x["tracked"] and tree == run("rev-parse", head + "^{tree}").stdout.strip():
            raise RuntimeError("snapshot tree equals HEAD although files were edited")
        msg = f"halt snapshot 2026-10-22 23:35 of {x['path']} (branch {x['branch']}): uncommitted work at the unclean stop"
        c = run("commit-tree", tree, "-p", head, "-m", msg).stdout.strip()
        if not c:
            raise RuntimeError(r.stderr[-300:])
        run("branch", "-f", name, c)
        out.append(dict(path=x["path"], branch=name, commit=c, head=head))
        print("saved", name, c[:10], flush=True)
    except Exception as e:
        out.append(dict(path=x["path"], error=str(e)))
        print("FAILED", x["path"], e, flush=True)
    finally:
        if os.path.exists(idx):
            os.unlink(idx)
json.dump(out, open("/Users/bob/devlop/codeteam/scratchpad/usage/snapshots.json", "w"), indent=1)
print("done", sum(1 for o in out if "commit" in o), "saved,", sum(1 for o in out if "error" in o), "failed")
