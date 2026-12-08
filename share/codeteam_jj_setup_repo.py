"""setup_repo: make a folder a colocated jj repository tracking the base, or under history "ccwuji" have ccwuji set it
up, for codeteam_jj.setup_repo."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf

# The test tool's records in a folder's top (SPEC v5.5 §11, step 4): never part of a commit.
_TEST_RECORD = "/.test-record*"


def setup_repo(repo, *, config, base, remote="origin", run=None, integration=None, zones=None, root_files=(),
               build_dirs=(), runs_ccjin=True) -> bool:
    """Make repo a jj repository tracking base and return True if it ran `jj git init`; under history "ccwuji", set
    repo up for ccwuji instead and return True if ccwuji wrote its config, False if the same config was there.

    The ccwuji setup checks ccwuji's version; runs `ccwuji init` with origin base, the integration branch, the
    remote, each zone with its paths (zones maps a zone to its list of paths, taken as given), each root file, each
    build-output folder and the evidence rule; installs ccwuji's guard hooks; and adds /.test-record* once to the
    exclude file git names for repo. integration and zones are ccwuji's, and ccwuji needs both. A refusal raises
    JjError with ccwuji's answer on its `answer` (a foreign hook is named in its lines), and nothing after it runs.
    runs_ccjin (whether the team runs ccjin) chooses the evidence name a publish may prove itself with: ccjin-proven
    when True, g7-passed when False; history jj ignores it."""
    repo = host.Path(repo)
    if host.history() == "ccwuji":
        return _ccwuji_setup(repo, config, base, remote, run, integration, zones, root_files, build_dirs, runs_ccjin)
    host.require_version(repo, config=config, run=run)
    initialized = not (repo / ".jj").is_dir()
    if initialized:
        # Colocated so the existing git repository and its tools keep working on the same commits.
        host._jj(["git", "init", "--colocate"], repo, config, run)
    # Without tracking, `jj git push` refuses the bookmark (trial finding 6).
    host._jj(["bookmark", "track", f"{base}@{remote}"], repo, config, run)
    return initialized


def _ccwuji_setup(repo, config, base, remote, run, integration, zones, root_files, build_dirs, runs_ccjin):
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
    host.codeteam_ccwuji(["guard", "install"], repo, config=config, run=run)
    _exclude_test_records(repo, config, run)
    # ccwuji answers "written" when it wrote the config and "already-done" when the same config was there.
    return answer["outcome"] == "written"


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
