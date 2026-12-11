"""Team.approve_dirs, bound in the class body in team/team.py."""
import json
import os
from pathlib import Path


def approve_dirs(self):
    """Every session folder trusted, and its .claude links (outside the folder) approved as
    imports, so no session starts on a dialog (codeteam v1 trusts only)."""
    dirs = sorted({str(s.cwd) for s in self.sessions()})
    cfg_path = Path(os.environ.get("CODETEAM_CLAUDE_JSON", Path.home() / ".claude.json")).expanduser()
    flags = ("hasTrustDialogAccepted", "hasClaudeMdExternalIncludesApproved",
             "hasClaudeMdExternalIncludesWarningShown")
    for _ in range(5):
        cfg = json.loads(cfg_path.read_text())
        projects = cfg.setdefault("projects", {})
        missing = [d for d in dirs if not all(projects.get(d, {}).get(f) for f in flags)]
        if not missing:
            return len(dirs)
        for d in missing:
            e = projects.setdefault(d, {})
            for f in flags:
                e[f] = True
        tmp = cfg_path.with_name(cfg_path.name + ".codeteam2.tmp")
        tmp.write_text(json.dumps(cfg, indent=2))
        tmp.replace(cfg_path)
    return len(dirs)
