FORK_KEYS = (r"^(remote\..*\.(url|pushurl|receivepack|vcs)|url\..*\.(insteadof|pushinsteadof)|"
              r"remote\.pushdefault|branch\..*\.pushremote)$")

_OPTIONS = {
    "-u", "--set-upstream", "-f", "--force", "--force-with-lease", "--force-if-includes",
    "-n", "--dry-run", "-v", "--verbose", "-q", "--quiet", "--no-verify", "--atomic",
    "--progress", "--porcelain", "-d", "--delete",
}


def _matches_fork(rest, remote):
    destination = None
    for word in rest:
        if word.startswith("-"):
            if word not in _OPTIONS and not word.startswith("--force-with-lease="):
                return False
        elif destination is None:
            destination = word
    return destination == remote


def upstream_push(rest: list[str], fork: dict[str, str], config: list[tuple[str, str | None]]) -> bool:
    if not _matches_fork(rest, fork["remote"]):
        return False
    urls = []
    for key, value in config:
        section, _, suffix = key.partition(".")
        subsection, dot, variable = suffix.rpartition(".")
        field = section.lower(), variable.lower()
        if not dot:
            if field == ("remote", "pushdefault"):
                return False
            continue
        if field in {("url", "insteadof"), ("url", "pushinsteadof"), ("branch", "pushremote")}:
            return False
        if subsection != fork["remote"]:
            continue
        if field in {("remote", "pushurl"), ("remote", "receivepack"), ("remote", "vcs")}:
            return False
        if field == ("remote", "url"):
            urls.append(value)
    return urls == [fork["url"]]
