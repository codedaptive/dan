from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs

# Each fixed key's (jj text, ccwuji text); _team_words adds the keys whose text names the team's own paths. render
# replaces keys one at a time, so a nested placeholder renders only if its key comes later: the one value that holds
# one is the fold's `{{lane}}`, which render_roles adds after these values (the zone role's own lane).
_WORDS = {
    "vcs": ("jj", "ccwuji"),
    "zone_folder_kind": ("a jj workspace with a `.git` file", "a ccwuji zone folder"),
    "request_folder_kind": ("a sparse jj folder", "a sparse ccwuji folder"),
    "lead_verbs": ("`jj diff`, `jj log`, `jj status`, `jj commit` on its own units",
                   "`ccwuji status`, `ccwuji log`, `git diff`, `git log`, `ccwuji save \"<sentence>\"` on its own "
                   "units"),
    "verb_resolve": ("`jj resolve`", "`ccwuji resolve`"),
    "lead_never": ("Never `jj bookmark`, `jj workspace`, `jj rebase`, `jj squash` or `jj git`: the commands above do "
                   "those steps.",
                   "Never `ccwuji join`, `ccwuji need`, `ccwuji snapshot`, `ccwuji folder`, a landing verb or `jj`: "
                   "the commands above do those steps."),
    "vcs_rule_zone": (
        "Every jj call, yours and your leads', goes through the team's jj wrapper, first on the session's PATH; it "
        "carries the team's jj settings. Never `jj config set`, and never set JJ_CONFIG yourself. You run no "
        "`jj bookmark`, `jj workspace`, `jj squash`, `jj rebase` or `jj git`: the commands below do those steps.",
        "Every ccwuji call, yours and your leads', runs `ccwuji` itself; this team runs no `jj`. In its own folder an "
        "agent runs `ccwuji save \"<sentence>\"`, `ccwuji absorb` and `ccwuji resolve`, and the reads "
        "`ccwuji status`, `ccwuji log`, `git diff` and `git log`. Every other ccwuji verb moves a branch, a folder or "
        "a record and is the landing script's (`ccwuji snapshot` is the end-of-turn hook's): you run no "
        "`ccwuji join`, `ccwuji need`, `ccwuji folder` or landing verb; the commands below do those steps."),
    "vcs_rule": (
        "- Every jj call goes through the team's jj wrapper, first on the session's PATH. Never `jj config set`, and "
        "never set JJ_CONFIG yourself.",
        "- This team runs no `jj`. In a folder of your own you run `ccwuji save \"<sentence>\"`, `ccwuji absorb` and "
        "`ccwuji resolve`, and the reads `ccwuji status`, `ccwuji log`, `git diff` and `git log`; every other ccwuji "
        "verb moves a branch, a folder or a record and is the landing script's."),
    "kong_fold": (
        "Then the fix is folded in with `jj squash --from <fix> --into <squash>`; the squash keeps its change ID. The "
        "fold edits the squash, so like a rework it waits until none of the zone's request folders is open. Then "
        "remove the folder with `jj workspace remove`.",
        "Then the landing script folds your fix, and only it, into the squash that is out, keeping its "
        "`Wuji-Change-Id`; work joined to the zone since the squash stays out. You run the fold through the landing "
        "script, never as a ccwuji verb; its command is not built yet (Wuji's verb behind it is still to come). The "
        "fold edits the squash, so like a rework it waits until none of the zone's request folders is open. Then the "
        "fix's folder is removed."),
    "fix_diff": (" (`jj interdiff`)", " (`ccwuji rereview`)"),
    "squash_change_id": ("", " (a squash's change ID is the value of its `Wuji-Change-Id` trailer; an approval records "
                             "it with the commit ID)"),
    "hidden_commit": (" Given a hidden commit's ID, jj makes it visible again and the squash becomes divergent.", ""),
    "verb_save": ("`jj commit`", "`ccwuji save \"<sentence>\"`"),
    "start_on_base": ("jj new", "git switch"),
}


def history_words(t) -> dict[str, str]:
    """The history-tool words of the v5.5 roles and texts, for t's `[land] history` (SPEC v5.5 §11 step 5): the
    ccwuji words when the parsed manifest says "ccwuji", else the jj words (SPEC v5.5 §11 step 3: a manifest without
    the key keeps jj). It reads t.m, not the manifest file, so a team built in memory gets its own words; the
    words that name the team's landing tool and record folder are built from t.manifest and t.root."""
    ccwuji = (t.m.get("land") or {}).get("history") == "ccwuji"
    return {key: pair[ccwuji] for key, pair in {**_WORDS, **_team_words(t)}.items()}


def _team_words(t) -> dict[str, tuple[str, str]]:
    """The (jj text, ccwuji text) of the keys that name t's landing tool and record folder (SPEC v5.5 §4 step 4,
    §5 step 2, §9 step 3): the lead's absorb range and the fold that clears a clean tip over older conflicted commits."""
    L = f"{host.TOOL_DIR / 'bin' / 'codeteam-land'} {t.manifest}"
    return {
        "verb_absorb": (
            "`jj absorb --into '<start>..@'`, where <start> is the `zone_boundary` in "
            f"`{t.root / 'land' / 'wo'}/<wo>.json` (read it again after each join; for a set member the range leaves "
            "out its partners' commits, and the zone guard names the exact command when it refuses another)",
            "`ccwuji absorb`"),
        "join_fold": (
            "; when you resolved on top and the folder's last commit is clean while older commits stay conflicted, "
            f"run `{L} fold {{{{lane}}}} --wo <wo>` (G1's records stand)", ""),
        "squash_fold": (
            f", and for a clean tip over older conflicted commits it names `{L} fold {{{{lane}}}}`: run it once the lead "
            "that resolved the conflicts has joined and no request folder is open on the zone", ""),
    }
