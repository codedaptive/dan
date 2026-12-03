"""jj steps for branch flow v5.5: the team's repository, its zone and request folders, joins, squashes and their review,
reworks, landing on integration, publishing the base and the moves of every zone after a publish. A team whose manifest
says `[land] history = "mr"` has mr (Mortar) run the functions with an mr path, each of which says so in its docstring
(history(), codeteam_mr), move_zones and fix_folder among them; landing sets (a list of zones, join's source) refuse
naming the function.

jj calls made through `_jj` run with JJ_CONFIG and XDG_CONFIG_HOME inside the team's folder, so none of them reaches
$HOME/.config/jj (git calls are not covered, nor is jj run outside this library unless it goes through the wrapper
share/jj-wrapper/jj first on PATH, which sets the same environment with jj_env);
git calls get JJ_CONFIG only, because git reads XDG_CONFIG_HOME for its own config."""

from contextlib import contextmanager
from dataclasses import dataclass
import fcntl
import importlib.util
import os
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.parse import quote

# Loaded by path: tests load this module by path, with share/ not on sys.path.
_jj_env_spec = importlib.util.spec_from_file_location("codeteam_jj_env",
                                                      Path(__file__).resolve().with_name("jj_env.py"))
_jj_env_module = importlib.util.module_from_spec(_jj_env_spec)
_jj_env_spec.loader.exec_module(_jj_env_module)
jj_env = _jj_env_module.jj_env

JJ = "/opt/homebrew/bin/jj"
# git is called for what jj has no command for: the repository's merge attributes (check-attr), and under mr the refs,
# commits, diffs, branches, worktrees, sparse list and file lists that mr has no verb to read.
GIT = "/opt/homebrew/bin/git"
MIN_VERSION = (0, 47, 1)
# The installed Mortar; its --json answers are what codeteam_mr reads. With no absolute home (HOME relative, or no home
# found for the user) the bare name is looked up on PATH: a relative path would run whatever sits under the current folder.
MR = _mr if os.path.isabs(_mr := os.path.expanduser("~/.local/bin/mr")) else "mr"
MR_MIN_VERSION = (0, 3, 0)
# mr's --actor on the verbs codeteam runs for the team; a request's own verbs (need, join, save, status) carry none.
ACTOR = "codeteam-land"
# The folder that holds the ZIT locks and the squash records, commit records and carried lists, by history: mr keeps no
# .jj, so under mr they live in .git.
STATE_FOLDER = {"jj": ".jj", "mr": ".git"}
# Every call passes this so a command that would open an editor fails instead of
# waiting on a terminal nobody watches. The value is a TOML string: jj 0.47.1 refuses
# a bare false, which TOML reads as a boolean.
NO_EDITOR = ("--config", 'ui.editor="false"')
# Beside the team's jj config: jj keeps each repository's config in <it>/jj/repos/<id>/ (S-6, team/settled.md).
CONFIG_HOME = "jj-config-home"
LOCK_NAME = "codeteam-folder-add.lock"
# Per-zone files in the STATE_FOLDER: the ZIT lock, the change ID of the zone's last squash (the S-2 record), that
# squash's change ID and current commit ID (the commit record), and the change and commit IDs of every original a
# squash or rework carried (the carried list), kept through publish and withdraw.
ZIT_LOCK_PREFIX = "codeteam-zit-"
SQUASH_PREFIX = "codeteam-squash-"
# Must not start with SQUASH_PREFIX: the loop's v2/codeteam2/squash_held.py reads every file with that prefix in the
# state folder as a change-ID record.
SQUASH_COMMIT_PREFIX = "codeteam-commit-"
# Must not start with SQUASH_PREFIX or SQUASH_COMMIT_PREFIX, so no reader of those records takes the list for one.
CARRIED_PREFIX = "codeteam-carried-"

_VERSION = re.compile(r"jj (\d+)\.(\d+)\.(\d+)")
# jj and Mortar write change IDs in the letters k-z and commit IDs in hex, so the two never overlap.
_CHANGE_ID = re.compile(r"[k-z]+")
_UNION_MERGE_ARGS = (
    """merge-args = ["-c", 'git merge-file -p --union "$0" "$1" "$2" > "$3"', "$left", "$base", "$right", "$output"]"""
)


class JjError(Exception):
    # mr's parsed answer when the error is an mr refusal (codeteam_mr) or rework's nothing-to-squash, so a caller can
    # read its outcome; else None.
    answer = None


# One line of `jj resolve --list`: the path, then "<n>-sided conflict" (trial 2, jj-trial-2.log:242-243).
_CONFLICT_LINE = re.compile(r"^(.+?)\s+\d+-sided conflict")
# jj names the commit `jj new --no-edit` made only in its "Created new commit" line (jj-trial-2.log:326-327,
# :535-536). Both streams are searched because that log merges them and cannot show which one jj writes.
_CREATED = re.compile(r"^Created new commit (\S+)\s", re.MULTILINE)
_LIST_COMMITS = 'commit_id ++ "\\n"'
# In jj 0.47.1 working_copies is a list of workspace refs and name() gives the workspace name (checked in scratch: WO-a-1).
_FOLDER_NAMES = 'working_copies.map(|w| w.name()).join("\\n") ++ "\\n"'
# One line of `jj resolve --list` with its description kept: "DECISIONS.md    2-sided conflict" (jj-land-publish-hand1.log:249).
_CONFLICT_DESCRIBED = re.compile(r"^(.+?)\s+(\d+-sided conflict.*)$")
# git merge-file takes exactly two sides and a base, so only a plain 2-sided conflict can be unioned; one
# "including 1 deletion" (jj-land-publish-hand2.log:482) cannot.
_UNION_CANDIDATE = "2-sided conflict"


# Loaded by path, like jj_env above; it hands codeteam_jj_divergent a live view of this module's namespace.
_load_spec = importlib.util.spec_from_file_location("codeteam_jj_load_with_host",
                                                    Path(__file__).resolve().with_name("codeteam_jj_load_with_host.py"))
_load_module = importlib.util.module_from_spec(_load_spec)
_load_spec.loader.exec_module(_load_module)
_divergent = _load_module.codeteam_jj_load_with_host(Path(__file__).resolve().with_name("codeteam_jj_divergent.py"), globals())
Divergent = _divergent.Divergent


def _take(path, names):
    """Load the file at path with `host` a live view of this module's namespace, and copy its listed names here."""
    piece = _load_module.codeteam_jj_load_with_host(path, globals())
    globals().update({name: getattr(piece, name) for name in names.split()})


# Every other name lives in a sibling codeteam_jj_<stem>.py, or in codeteam_mr.py and its pieces, loaded by path the
# same way; each sibling reads this module's names through `host`, so a name replaced on this module (_jj, _log,
# subprocess ...) reaches the moved code.
# Listed in load order: a class, and a function annotated with one, loads after the names it uses as it is made.
for _stem, _names in (
        ("manifest_path", "codeteam_manifest_path"), ("manifest", "codeteam_jj_manifest"),
        ("history", "codeteam_jj_history"),
        ("folders_open", "FoldersOpen"), ("sparse_list", "sparse_list"), ("file_list", "file_list"),
        ("fix_diff", "fix_diff"),
        ("current_commit", "current_commit"), ("fix_folder", "fix_folder"), ("run", "_run"), ("jj", "_jj"),
        ("git", "_git"), ("mr_commit", "_squash_by_change _mr_commit"), ("require_version", "require_version"), ("setup_repo", "setup_repo"),
        ("exclusive", "_exclusive"), ("try_exclusive", "_try_exclusive"), ("jj_dir", "_jj_dir"),
        ("add_folder", "_add_folder"),
        ("add_zone_folder", "add_zone_folder"), ("add_request_folder", "add_request_folder"),
        ("widen_folder", "widen_folder"), ("widen_state", "widen_state"), ("widen_needed", "widen_needed"),
        ("remove_folder", "remove_folder"), ("join_result", "JoinResult"),
        ("squash_class", "Squash"), ("merge_check", "MergeCheck"), ("zone_file", "_zone_file"),
        ("zit_lock", "zit_lock"), ("zit_try_lock", "zit_try_lock"), ("log", "_log"), ("visible_commits", "visible_commits"),
        ("write_record", "_write_record"),
        ("record_commit", "_record_commit"), ("carried", "_carried"), ("record_carried", "_record_carried"),
        ("conflicted_paths", "_conflicted_paths"), ("created", "_created"),
        ("squashed_ancestors", "_squashed_ancestors"),
        ("join", "join"), ("recorded", "_recorded"), ("squash_out_id", "_squash_out"), ("squash_out", "squash_out"),
        ("squash_recorded", "squash_recorded"),
        ("refuse_open_folders", "_refuse_open_folders"), ("squash", "_refuse_squash_out _make_squash squash"),
        ("withdraw", "withdraw"), ("read_squash", "_read_squash"), ("rework", "rework"), ("show", "show"), ("unchanged_since", "unchanged_since"),
        ("resolve_revision", "resolve_revision"), ("put_folder_on", "put_folder_on"), ("would_merge", "would_merge"),
        ("conflict_lines", "_conflict_lines"), ("union_paths", "union_paths"), ("union_step", "_union_step"),
        ("state", "_state"), ("landing", "Landing"), ("land", "_settle_merge land"),
        ("reset_integration", "reset_integration"), ("publish_refused", "PublishRefused"), ("publish", "publish"),
        ("zone_move", "ZoneMove"), ("move_refusal", "_move_refusal"), ("drop_zone_copy", "drop_zone_copy"),
        ("move_zones", "_settle_moved _squash_after_move _move_zone move_zones"),
        ("mr_move_zones", "_mr_move_zones"),
        ("config_text", "_toml_string _revset_string config_text"), ("write_config", "write_config")):
    _take(Path(__file__).resolve().parent / f"codeteam_jj_{_stem}.py", _names)
_take(Path(__file__).resolve().with_name("codeteam_mr.py"), "codeteam_mr")
_take(Path(__file__).resolve().with_name("codeteam_mr_require_version.py"), "mr_require_version")
del _stem, _names, _take


def history() -> str:
    """The team's history, "jj" or "mr", read from CODETEAM_MANIFEST's manifest on each call (codeteam_jj_history)."""
    return codeteam_jj_history(os.environ)
