from pathlib import Path
p=Path("/Users/bob/devlop/codeteam/bin/codeteam"); s=p.read_text()
def sub(o,n):
    global s; assert s.count(o)==1,o[:60]; s=s.replace(o,n)
sub('''        sys.exit(f"nothing to move: the files already match {branch}")
    new = commit_tree(t.repo, tree, [old], msg)''','''        sys.exit(f"nothing to move: the files already match {branch}")
    if t.gate:
        # commit-tree runs no hook, so the team's gates judge what lands here (HK2).
        # After the pull-down check above, so the source's current gate scripts run.
        cmd = t.gate.format(target=branch)
        r = subprocess.run(cmd, shell=True, cwd=src_wt, capture_output=True, text=True)
        if r.returncode:
            tail = "\\n".join((r.stdout + r.stderr).strip().splitlines()[-15:])
            sys.exit(f"gates refused the move to {branch} (`{cmd}` exit {r.returncode}):\\n{tail}")
    new = commit_tree(t.repo, tree, [old], msg)''')
sub('''        self.lane_effort = m.get("lane_effort", self.effort)''','''        self.lane_effort = m.get("lane_effort", self.effort)
        # Command run in the source worktree before squash, push-up or promote moves a
        # branch; {target} is the branch. Empty: no gate.
        self.gate = m.get("gate", "")''')
p.write_text(s)
m=Path("/Users/bob/devlop/codeteam/teams/moot.toml"); ms=m.read_text()
o='lane_effort = "high"\n'
assert ms.count(o)==1
add = "# Gates on codeteam's own commits (HK2): squash, push-up and promote run this first.\n" + 'gate = "make check-gates BASE={target}"\n'
m.write_text(ms.replace(o, o + add, 1))
print("ok")
