from __future__ import annotations

from pathlib import Path

from dan.runtime.git import worktree_records

from .resources import Resources


class RtSweep(Resources):
    def cmd_sweep(self, args):
        """Remove request worktrees whose work is in the SWT; report the rest once to the SWE."""
        swt = self.ports.files.realpath(args.swt)
        porcelain = self.git(swt, "worktree", "list", "--porcelain").stdout
        trees = worktree_records(porcelain)
        reported_file = Path(self.git(swt, "rev-parse", "--git-dir").stdout.strip())
        if not reported_file.is_absolute():
            reported_file = Path(swt) / reported_file
        reported_file = reported_file / "codeteam-sweep-reported"
        reported = (
            set(self.ports.files.read_text(reported_file).split()) if self.ports.files.exists(reported_file) else set()
        )
        unmerged = []
        for t in trees:
            path = t.get("worktree", "")
            if "/.claude/worktrees/agent-" not in path:
                continue
            wid = Path(path).name
            branch = t.get("branch", "").removeprefix("refs/heads/")
            in_swt = bool(self.git(swt, "log", "HEAD", "--format=%H", f"--grep=Worktree: {wid}").stdout.strip())
            no_own_work = (
                branch and self.git(swt, "merge-base", "--is-ancestor", branch, "HEAD", check=False).returncode == 0
            )
            clean = not self.git(path, "status", "--porcelain", check=False).stdout.strip()
            if (in_swt or no_own_work) and clean:
                self.git(swt, "worktree", "remove", path)
                if branch:
                    self.git(swt, "branch", "-D", branch, check=False)
                self.log(f"sweep: removed {wid}")
            else:
                unmerged.append(wid)
        new = [w for w in unmerged if w not in reported]
        if new and args.mail:
            inbox = self.mail_dirs(args.mail)[0]
            self.ports.files.ensure_folder(inbox)
            name = f"_sweep-{int(self.now())}.md"
            self.ports.files.write_text(inbox / name, "Request worktrees not yet in the SWT: " + ", ".join(new) + "\n")
            self.log(f"sweep: reported {', '.join(new)}")
        self.ports.files.write_text(reported_file, "\n".join(sorted(set(unmerged))) + "\n")
        return 0

    def git(self, swt, *a, check=True):
        return self.ports.run(["git", "-C", swt, *a], capture_output=True, text=True, check=check)
