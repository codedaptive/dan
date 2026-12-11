# cmd_revert: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_revert(team, a):
    rows = [json.loads(l) for l in (team.dir / "landed.log").read_text().splitlines() if l.strip()]
    row = next((r for r in reversed(rows) if a.wo in r.get("wos", []) and r.get("hash")), None) or \
        die(f"{a.wo} has not landed")
    if git(team.repo, "merge-base", "--is-ancestor", row["hash"], team.integration, check=False).returncode:
        die(f"{a.wo} is not promoted: it cannot be reverted from a tree cut from integration")
    # Inspect before cutting the tree: a squash landing needs no mainline, a two-parent merge needs parent 1.
    args = revert_args(out(team.repo, "rev-list", "--parents", "-n1", row["hash"]).split()[1:])
    rwo = f"revert-{a.wo}"
    wo_cut_git(team, row.get("zone", "orc"), rwo)
    rec = team.wo(rwo)
    env = dict(os.environ, GIT_AUTHOR_NAME="codeteam-land", GIT_COMMITTER_NAME="codeteam-land",
               GIT_AUTHOR_EMAIL="codeteam@local", GIT_COMMITTER_EMAIL="codeteam@local")
    git(rec["tree"], *args, row["hash"], env=env)
    # git's own body names the reverted commit id; keep its subject and name the work order instead.
    git(rec["tree"], "commit", "--amend", "-q", "-m",
        out(rec["tree"], "log", "-1", "--format=%B").splitlines()[0] + f"\n\nThis reverts {a.wo}.\n\n" + MADE_BY, env=env)
    rec["made_by"] = "codeteam-land"
    team.save_wo(rec)
    cmd_land(team, argparse_ns(wo=rwo, with_=[], untested=False))
