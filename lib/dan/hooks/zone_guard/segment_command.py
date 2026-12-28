import os

from dan.hooks.words.strip_prefix import strip_prefix
from dan.hooks.zone_guard.segments import segments
from dan.hooks.zone_guard.split_redirects import split_redirects
from dan.hooks.zone_guard.stdin_file import stdin_file
from dan.hooks.zone_guard.strip_keywords import strip_keywords


def _untrusted_from(toks):
    if "coproc" in toks:
        return 0
    for i, token in enumerate(toks):
        definition = token == "cat" and (toks[i + 1:i + 3] == ["(", ")"] or toks[i - 1:i] == ["function"])
        if definition or token.startswith("PATH=") or token in ("alias", "hash"):
            return len(segments(toks[:i + 1])) - 1
    return len(toks)


class SegmentCommand:
    @classmethod
    def line(cls, toks: list[str]) -> list["SegmentCommand"]:
        limit = _untrusted_from(toks)
        return [cls(seg, i < limit) for i, seg in enumerate(segments(toks))]

    def __init__(self, original: list[str], trusted: bool):
        self.seg = strip_keywords(original)
        raw, _ = split_redirects(self.seg)
        envs, words = strip_prefix(raw)
        prefix = set(map(os.path.basename, raw[:len(raw) - len(words)]))
        command = os.path.basename(words[0]) if words else None
        self.has_program = bool(words)
        self.redirects_exec = command == "exec" or (not words and "exec" in prefix)
        self.opaque = command in ("eval", "exec") or "exec" in prefix or bool({" split", " shell"} & envs.keys())
        self.files = _cat_files(envs, words) if trusted else []

    def later_stdins(self, ctx, cwd: str | None, sources: list[int | str], commands: list["SegmentCommand"]) -> list:
        if not self.redirects_exec:
            return []
        sin = stdin_file(ctx, self.seg, cwd)
        if sin is None:
            return []
        for source in sources:
            if isinstance(source, int):
                commands[source].files = []
        return [sin]


def _cat_files(envs, words):
    if "PATH" in envs or any(k.startswith(" ") for k in envs):
        return []
    if not words or words[0] not in ("cat", "/bin/cat", "/usr/bin/cat"):
        return []
    return words[1:]
