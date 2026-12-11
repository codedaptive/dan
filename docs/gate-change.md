# Proving a gate change

A gate change is proven by a real `codeteam push-up` through the new gate on a throwaway team, never by running the
gate line by hand (R-6, S-10). The push-up's output is the proof, quoted where the change is asked for.

## When this applies

- a change to a team's `gate` line in its manifest;
- a change to the PATH or environment bin/codeteam gives the gate (the `os.environ["PATH"]` line near the top of
  bin/codeteam, and the environment it sets for its subprocesses);
- a change to a tool the gate runs.

This includes Orc's merge gate and the lane tests (S-10).

Do not run the line by hand. A by-hand run uses your shell's PATH, not the one bin/codeteam gives the gate. The
by-hand runs of 02:57 and 04:08 on 2026-11-02 missed the PATH line in bin/codeteam (S-9, withdrawn bullet), and the gate then refused every
push-up for 41 minutes (R-6).

Never try it on a live team (rules/product.md). Every command below uses a scratch folder and a manifest in it.

## Steps

Run these in one shell, in order. The variables carry from one step to the next.

**0. The codeteam under test.** Use the bin/codeteam of the worktree that holds the change, never
the live checkout of main:

    CT=/path/to/your/worktree/bin/codeteam

Set a git identity, and point codeteam's config files into the scratch folder, as tests/run.sh does, so the live
ones are never read or written:

    export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t
    SCRATCH=$(mktemp -d "${TMPDIR:-/tmp}/gate-change.XXXXXX")
    export GIT_CEILING_DIRECTORIES="$SCRATCH"
    export CODETEAM_CLAUDE_JSON="$SCRATCH/claude.json"
    echo '{}' > "$CODETEAM_CLAUDE_JSON"
    export CODETEAM_WINDOWS="$SCRATCH/no-windows.toml"

**1. The product repos and the base checkout.** Three pieces: `github` is the origin (codeteam backs branches up
there), the bare clone `repos/gatedemo.git` is the anchor codeteam works in, and the base checkout is a worktree of
the anchor in `design/`:

    mkdir -p "$SCRATCH/seed/kits/AKit" "$SCRATCH/repos/github" "$SCRATCH/team/design"
    git init -q -b develop "$SCRATCH/seed"
    echo a > "$SCRATCH/seed/kits/AKit/a"
    echo s > "$SCRATCH/seed/README"
    git -C "$SCRATCH/seed" add -A
    git -C "$SCRATCH/seed" commit -qm init
    git init -q --bare -b develop "$SCRATCH/repos/github/gatedemo.git"
    git -C "$SCRATCH/seed" push -q "$SCRATCH/repos/github/gatedemo.git" develop
    git clone -q --bare "$SCRATCH/repos/github/gatedemo.git" "$SCRATCH/repos/gatedemo.git"
    git -C "$SCRATCH/repos/gatedemo.git" worktree add -q "$SCRATCH/team/design/gatedemo-develop" develop

**2. The throwaway manifest.** Its top-level keys come before the first table, so the `gate` line goes above
`[[lanes]]`. The team has one lane, `AKit`, the one folder in the seed:

    cat > "$SCRATCH/gatedemo.toml" <<EOF
    product = "gatedemo"
    repo = "$SCRATCH/team/design/gatedemo-develop"
    base = "develop"
    worktree_root = "$SCRATCH/team"
    gate = "python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))'"

    [[lanes]]
    glob = "kits/*"
    EOF

Put the gate under test in the `gate` line. Quoting rules for it:

- The value is a TOML basic string in double quotes. Single quotes inside it are fine. A double quote inside it must
  be written `\"`, and a backslash must be doubled.
- The gate runs through Python's `str.format` with `target` set to the branch. The only brace it may contain is
  `{target}`. Any other `{` or `}` makes the push-up fail with a Python error before the gate runs.
- The gate runs in the lane's worktree with `shell=True`, so `$VAR` and `$(...)` are the shell's. If the gate
  contains `$`, write the manifest with the gate line in its own quoted heredoc (`<<'EOF'`), not the unquoted one above.

**3. Init the team.** Look at the plan first, then build it. `--dry-run` changes nothing:

    "$CT" init "$SCRATCH/gatedemo.toml" --all-lanes --dry-run
    "$CT" init "$SCRATCH/gatedemo.toml" --all-lanes

The plan names one lane, `AKit`. The lane's worktree is `workcrews/AKit/gatedemo-exchange-AKit` under the team
folder.

**4. One in-zone commit in the lane's worktree.** Find the worktree by its branch, `lane/AKit`:

    LANE_WT=$(git -C "$SCRATCH/repos/gatedemo.git" worktree list --porcelain | awk '/^worktree /{w=$2} /^branch refs\/heads\/lane\/AKit$/{print w}')
    echo "$LANE_WT"
    echo "gate proof" > "$LANE_WT/kits/AKit/gate.txt"
    git -C "$LANE_WT" add kits/AKit/gate.txt
    git -C "$LANE_WT" commit -qm "A adds gate.txt"

The file must sit inside the lane's zone (`kits/AKit`). A path outside the walls is refused before the gate runs
(R-3), so an out-of-zone commit would test the walls, not the gate.

**5. Push up through the new gate.** Run it under cron's bare PATH, as the live loops run codeteam. bin/codeteam
adds its own PATH in front of this one, so the gate sees what the loops see. For a PATH change this is the whole
point of the run:

    env PATH=/usr/bin:/bin "$CT" push-up "$SCRATCH/gatedemo.toml" AKit -f gate1 -m "gate proof"

Two outcomes:

- Accepted: `pushed feature gate1 to exchange as <sha>`. Quote this line as the proof.
- Refused: `gates refused the move to exchange (<gate> exit N):`, then the gate's own output. Nothing moves, and the
  push-up exits non-zero. Quote this line too: a refusal under the new gate is also evidence.

**6. Read the result.** The feature is on the throwaway exchange:

    git -C "$SCRATCH/repos/gatedemo.git" show exchange:kits/AKit/gate.txt

An accepted push-up also writes the python3 and git versions it ran with into the feature's record, under
`tool_versions` (R-5). The record is `team/team.json` under the team folder (`$SCRATCH/team`):

    python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['features']['gate1']['tool_versions'][-1])" "$SCRATCH/team/team/team.json"

Each entry holds the exchange commit, and `python3` and `git` as `<first line of --version> (<path>)`, resolved
on the PATH bin/codeteam gave the gate, then in ~/.local/bin. Quote it with the push-up line: it shows which python3 the gate ran.

**7. Remove the team, then the scratch folder.** `teardown` removes the team's worktrees, sessions and branches. It
also unregisters the CodeGraph projects `init` pinned for the team's worktrees, and any project CodeGraph registered
on its own under the team's `workcrews/`. It does that with `codegraph project remove`, which deletes nothing on disk,
so no manual step is needed. It keeps the base checkout and the product repo, so the scratch folder itself is removed
by hand:

    "$CT" teardown "$SCRATCH/gatedemo.toml" --dry-run
    "$CT" teardown "$SCRATCH/gatedemo.toml"
    rm -rf "$SCRATCH"

Remove only the folder `mktemp` made in step 0.

## The standing example

tests/run.sh's push-up gate check (R-5) is this procedure run as a test. Its throwaway team's gate asserts that
`command -v python3` is `/opt/homebrew/bin/python3` at Python 3.11 or later. It asserts on the command path and not on
`sys.executable`: Homebrew's python3 is a symlink, and `sys.executable` reports its versioned target under
`/opt/homebrew/opt/`, not `/opt/homebrew/bin/python3`, so a prefix test on it fails under the right interpreter.

## Where the rules are

- R-6 (the rules register, not in this repository): a gate change is proven by a real push-up through it on a throwaway team.
- R-5 (the rules register, not in this repository): bin/codeteam puts Homebrew first on the PATH it gives every tool; the gate proof runs
  under cron's bare PATH.
- S-10 (the settled list, not in this repository): what a gate change covers, and the rule's reasons.
