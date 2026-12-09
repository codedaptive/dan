"""setup_repo: have ccwuji set a repository up, for codeteam_jj.setup_repo."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf

# The test tool's records in a folder's top (SPEC v5.5 §11, step 4): never part of a commit.
_TEST_RECORD = "/.test-record*"


def setup_repo(repo, *, config=None, base, remote="origin", run=None, integration=None, zones=None, root_files=(),
               build_dirs=(), runs_ccjin=True) -> bool:
    """Set repo up for ccwuji and return True if ccwuji wrote its config, False if the same config was there.

    The setup checks ccwuji's version; runs `ccwuji init` with origin base, the integration branch, the remote, each
    zone with its paths (zones maps a zone to its list of paths, taken as given), each root file, each build-output
    folder and the evidence rule; installs ccwuji's guard hooks, with `--chain <folder>` when repo's git config
    codeteam.guardChain names the folder of the repository's own hooks to run under the guard (unset or empty: no
    chain); and adds /.test-record* once to the exclude file git names for repo. ccwuji needs both integration and
    zones: a missing one raises JjError before any process starts. A refusal raises JjError with ccwuji's answer on
    its `answer` (a foreign hook is named in its lines), and nothing after it runs. runs_ccjin (whether the team runs
    ccjin) chooses the evidence name a publish may prove itself with: ccjin-proven when True, g7-passed when False."""
    repo = host.Path(repo)
    missing = [name for name, value in (("integration", integration), ("zones", zones)) if not value]
    if missing:
        raise host.JjError(f"ccwuji init at {repo} needs {' and '.join(missing)}")
    host.ccwuji_require_version(repo, config=config, run=run)
    zone_args = [arg for zone, paths in zones.items() for arg in ("--zone", f"{zone}={','.join(paths)}")]
    # The evidence rule (SPEC v5.5 §11): ccwuji's land and publish refuse a repository whose config has none. A publish
    # needs any one of the names joined by `|`; a hotfix publishes through the hotfix rule.
    proof = "ccjin-proven" if runs_ccjin else "g7-passed"
    answer = host.codeteam_ccwuji(["init", "--origin", base, "--integration", integration, "--remote", remote, *zone_args,
                                   *_each("--root-file", root_files), *_each("--build-dir", build_dirs),
                                   "--require-land", "approval",
                                   "--require-publish", f"{proof}|comments-only|g7-no-new-failure",
                                   "--require-hotfix", "hotfix-tested"],
                                  repo, config=config, run=run)
    chain = _guard_chain(repo, config, run)
    host.codeteam_ccwuji(["guard", "install", *(["--chain", chain] if chain else [])], repo, config=config, run=run)
    _exclude_test_records(repo, config, run)
    # ccwuji answers "written" when it wrote the config and "already-done" when the same config was there.
    return answer["outcome"] == "written"


def _guard_chain(repo, config, run):
    # git config --get exits 1 for an unset key, which _git raises as JjError: unset reads as no chain.
    try:
        return host._git(["config", "--get", "codeteam.guardChain"], repo, config, run).stdout.strip()
    except host.JjError:
        return ""


def _each(option, values):
    return [arg for value in values for arg in (option, value)]


def _exclude_test_records(repo, config, run):
    """Add _TEST_RECORD to the exclude file git names for repo, once, keeping its other lines."""
    exclude = repo / host._git(["rev-parse", "--git-path", "info/exclude"], repo, config, run).stdout.strip()
    text = exclude.read_text() if exclude.is_file() else ""
    if _TEST_RECORD in text.splitlines():
        return
    exclude.parent.mkdir(parents=True, exist_ok=True)
    exclude.write_text(text + ("\n" if text and not text.endswith("\n") else "") + _TEST_RECORD + "\n")
