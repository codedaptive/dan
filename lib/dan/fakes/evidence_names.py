from pathlib import Path


def evidence_names(self, repo: Path, commit: str) -> frozenset[str]:
    return frozenset(self.evidence.get(commit, ()))
