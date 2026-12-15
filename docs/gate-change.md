# Checking a landing rule

A **gate** is a decision that lets a change advance or sends it back for work. Check a
gate through the Dan command that makes the decision. Running a checker by itself misses
the working directory, environment, Git state and saved results Dan uses.

Use this procedure when you change the team's coding rules, test selection, approval
policy, publication checks or the environment a tool receives.

## Prepare a disposable team

Use a separate [team setup](new-team.md) with a disposable Git repository and remote.
Keep the agents halted while you drive the commands yourself. Choose a zone with a
small code change and a test that exercises it. The example uses an `app` zone and
a work order named `empty-input`. A work order records the goal and the condition
that tells the lead when the request is done.

Run the examples in one shell from the Dan checkout that contains your change.
Set `manifest` to the absolute path of the disposable team's manifest. Confirm
that its `repo`, `base`, `worktree_root` and remote all belong to the trial.
The team should have [Jin 2.0 enabled](new-team.md#10-enable-landing-and-preview-setup)
and use reviewer approval for this example.

```sh
land="$PWD/bin/codeteam-land"
request=$(python3 "$land" "$manifest" wo-cut app empty-input \
  --goal "Reject an empty input file" \
  --done "The importer reports empty input and creates no records")
```

The command prints the path of the new request worktree, captured here in `request`.
Check that the path belongs to the disposable team before editing.

## Exercise both outcomes

First make a change that should fail the rule under review. For example, add an empty-input
test and leave the importer unchanged. Save the work in the request folder and check it.
Run each command separately and inspect the result before continuing.

```sh
(cd "$request" && ccwuji save "Check the empty input case")
(cd "$request" && python3 "$land" "$manifest" tool-check --wo empty-input)
python3 "$land" "$manifest" join empty-input
```

The rule check runs in the request worktree. A join requires a passing rule check for the
saved tree. Dan asks Jin to check the request against the zone's current commit with
`cjin prove --base <commit>`. If the request moves onto newer zone work, Dan checks it
against the new commit before joining it.

For a request gate, confirm that the expected rule stopped the join, the zone stayed at
its previous commit and the request folder still contains your work. Fix the cause,
save the correction with `ccwuji save "Reject empty input"` in that folder and repeat
`tool-check` and `join`. A successful join can remove the request folder.

For a later gate, start with a request that passes the earlier steps. Introduce the
condition you want to check at the relevant step below. Stop at the first unexpected
result. Use a fresh work order for a correction after a successful join.

## Check the zone and review the squash

The coordinator checks the joined work with the zone integration command, `zit`.
Once it passes, combine the zone's work into one commit, called a **squash**.

```sh
python3 "$land" "$manifest" zit app
python3 "$land" "$manifest" squash app -m "Reject empty input"
```

The squash output gives a change ID and a commit ID. Set `change` and `commit` to those
values. The change ID follows the squash across revisions. The commit ID identifies
the exact revision the reviewer sees.

```sh
python3 "$land" "$manifest" show "$change"
python3 "$land" "$manifest" would-merge "$change"
```

The second command tries the merge without moving the integration branch. Review the
diff and check the result. Approve only the revision you reviewed.

```sh
python3 "$land" "$manifest" approve "$change" "$commit"
```

## Check integration and publication

The integrator lands the approved squash on the integration branch. For a code change,
Dan waits for the integration check, called G7.

```sh
python3 "$land" "$manifest" land-change "$change"
python3 "$land" "$manifest" g7-run
```

Dan runs `cjin prove` in the integration worktree and records the tested commit and
Jin result IDs. If the check fails, confirm the base stayed put. Use `cjin show` in
the integration worktree to inspect the results. A refusal to select tests also stops
the landing. Resolve the cause Jin names before trying again.

**The next command publishes to the trial team's base and can push to its remote.**
Run it only after the integration check passes.

```sh
python3 "$land" "$manifest" land-verdict "$change" pass
```

Before moving the base, Dan asks `cjin proven <commit>` about the exact integration
commit. This lookup starts no tests. If the commit changed or Jin cannot confirm it,
the base must stay where it was. On success, compare the base with the commit that
passed the check.

In the pull request, include the input that triggered the refusal, the reason Dan
gave, the corrected input and which branches moved. The
[landing tests](../tests/unit/test_landing_proof.py) show how to exercise a moved
commit, a refused request and an incomplete run in isolation.
