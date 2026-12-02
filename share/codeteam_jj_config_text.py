"""config_text: the team's jj config text, for codeteam_jj.config_text."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _toml_string(value):
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return '"' + host.re.sub(r"[\x00-\x1f\x7f]", lambda m: f"\\u{ord(m.group()):04x}", escaped) + '"'


def _revset_string(value):
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return '"' + host.re.sub(r"[\x00-\x1f\x7f]", lambda m: f"\\x{ord(m.group()):02x}", escaped) + '"'


def config_text(*, user_name, user_email, base_bookmark, auto_track=()) -> str:
    """Return the team's jj config text.

    The base bookmark is the one bookmark, besides trunk and tags, made an immutable head, whether it is a local
    bookmark or is on a git remote (jj excludes its @git copy by default). An empty base_bookmark raises ValueError.

    [snapshot] auto-track never starts tracking zone-tool's .test-record* files at the workspace root, with or without
    auto_track; a file jj already tracks stays tracked, and a .test-record* file in a subfolder is not excluded.

    [snapshot] max-new-file-size = "16MiB" raises jj's 1 MiB default, so snapshots take new files such as ccjin
    receipts (up to about 1.3 MiB) that the default refuses.

    [git] abandon-unreachable-commits = false stops an import from Git abandoning commits that a removed git ref used
    to reach, so the commits of a request folder, which no bookmark holds and only its workspace reaches, survive.

    The [ui] editor line makes describe or commit without -m fail with a codeteam message instead of opening an editor.
    """
    if not base_bookmark:
        raise ValueError("a base bookmark is required")
    lines = ["[user]", f"name = {_toml_string(user_name)}", f"email = {_toml_string(user_email)}", "",
             "[snapshot]", "auto-update-stale = true", 'max-new-file-size = "16MiB"']
    fileset = "all()"
    if auto_track:
        globs = ('glob:"' + glob.replace("\\", "\\\\").replace('"', '\\"') + '"' for glob in auto_track)
        fileset = "(" + " | ".join(globs) + ")"
    # zone-tool writes .test-record.json and .test-record-<hash>.json at the folder root; jj would snapshot them into
    # the change and the join refuses them. ".test-record*" (no dash) covers both. root-glob, because the records sit
    # at the folder root and root-glob is relative to the workspace root, not the cwd jj runs in.
    lines.append("auto-track = " + _toml_string(fileset + ' ~ root-glob:".test-record*"'))
    # jj 0.47.1 defaults git.abandon-unreachable-commits to true: on an import from Git it abandons commits that a git
    # ref used to reach and no longer does (jj help -k config). A request folder's workspace holds its commits with no
    # bookmark, so deleting a git ref that once reached them would abandon the request's work.
    lines += ["", "[git]", "abandon-unreachable-commits = false"]
    # Without it an agent's jj describe/commit without -m waits on an editor nobody sees. A TOML string because
    # jj 0.47.1 refuses a bare false; jj splits it with shell quoting (checked on real jj 0.47.1).
    lines += ["", "[ui]", "editor = \"sh -c 'echo codeteam: jj has no editor for agents, give the message with -m >&2; exit 1'\""]
    # jj 0.47.1's default immutable_heads() includes untracked_remote_bookmarks(), so a plain git push of a zone or
    # integration bookmark would freeze its commits; the alias makes only trunk, tags and the base bookmark immutable
    # heads (their ancestors are immutable too). The base is an immutable head whether it is a local bookmark or only
    # a remote one: bookmarks() finds the local, remote_bookmarks() the remote (checked on jj 0.47.1: it finds the
    # base on origin after the local bookmark is forgotten).
    # exact: because bookmarks("x") is a glob in 0.47.1, and a bare name errors while the bookmark does not exist
    # yet, which would fail the alias; exact: of a missing name is an empty set in both, and
    # remote_bookmarks(exact:"develop/1.1") does not match develop/1.1.x.
    # remote_bookmarks() has no remote argument: write_config is not given the remote's name, so it matches the base on
    # every remote except jj's @git copy, which jj excludes by default (jj help -k revsets; checked on jj 0.47.1 with
    # @git ahead of @origin), and a base on another remote being immutable is harmless.
    s = _revset_string(base_bookmark)
    alias = "present(trunk()) | tags() | bookmarks(exact:" + s + ") | remote_bookmarks(exact:" + s + ")"
    lines += ["", "[revset-aliases]", f'"immutable_heads()" = {_toml_string(alias)}']
    lines += ["", "[merge-tools.union]", 'program = "sh"', host._UNION_MERGE_ARGS,
              "merge-tool-edits-conflict-markers = false", ""]
    return "\n".join(lines)
