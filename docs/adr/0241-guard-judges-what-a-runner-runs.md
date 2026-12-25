# 0241: The zone guard judges what a runner runs; a script's later words are data

- **Status:** accepted. The SPEC line goes into `lib/dan/hooks/zone_guard/SPEC.md`'s runner list in hooks' docs
  pass, as ADR 0178's lines did.
- **Date:** 2026-12-24
- **Who decided:** the designer, taking Orc-Dan's recommendation (#50078, on hooks #50051, Kong's sev 1 residual
  of ff-sec-target-first 7e302d2fc). This replaces my answer to Coord-hooks #50094, which made every later word data.

## What changed in the spec

The zone guard's SPEC names, once, the runners whose arguments are a command they execute. Today they are xargs,
`find -exec`, the shells and the other wrappers its runner list names. This ADR adds `parallel`, `docker exec`,
`docker run` and `kubectl exec`. For each of them:
- **The command line it runs is judged.** The words after the runner's own options and operands are judged as a
  command line, as the guard already judges what xargs or `find -exec` runs. So a shell, a quoted `SHELL` word
  with `-s` fed by stdin, or another wrapper there is judged like one typed directly.
- **After that command's own program, the program's arguments are data,** unless that program is itself a runner or
  a shell. The same rule applies one level down.

**A script's argv is data.** `python3 t.py <words>`, and any interpreter given a script operand, passes the words
after the script to the script as argv. The interpreter does not run them, so the guard treats them as data. What
the script does with them is a script-file matter (Q-dan-guard-scripts, open with Bob).

## Why

- **The difference is what the tool does with its arguments.** parallel runs its arguments as commands, and docker
  and kubectl exec run theirs as a program with its argv. python3 hands them to a script as strings. A guard that
  already re-judges what xargs runs, but not what parallel runs, has a hole of the same shape it closed for xargs.
- **These are forms an agent reaches for,** not lines built only to get past the guard. So they are in scope under
  either answer to Q-dan-guard-threat-model.
- **Data after a script operand keeps scripts usable.** Refusing a script's later words would refuse every script
  that takes a variable argument (Coord-hooks #50052), which is the pinned control `python3 t.py -v`.
- **One list, one place** (house rule 1). The runner list is the guard's one statement of which tools run their
  arguments. A new runner is one line there, not a new check.

## Amendment 1 (2026-12-24): a shell word fed by stdin under parallel, docker and kubectl

- **Who decided:** the designer, taking hooks' pick (#51084 (2)). hooks writes the lines into the zone guard SPEC's
  runner list in its docs pass.
- **parallel stays refused.** `echo x | parallel echo sh -s ::: a` is refused (`stdin_shell_argument.py`). parallel
  joins its words into shell text, and the guard does not read that text again as a shell line. So a shell word with
  `-s` anywhere in what parallel runs, while stdin feeds it, is refused. It is pinned as a documented over-refusal.
  The form is rare in ordinary work, and reading parallel's joined text would be new machinery that no recorded case
  asks for (Bob's guardrails ruling, creator #50151).
- **docker exec, docker run and kubectl exec pass it after a known non-runner.** They run a program with its argv,
  not shell text. So in `echo x | docker exec ctr echo sh -s` the program is `echo`, and `sh -s` is its data under
  the rule above. The line passes. A shell given directly as the program, such as `docker exec -i ctr sh -s`, is
  still judged as a shell.
- **Only a program on the guard's `NOT_RUNNERS` list makes its later words data** (hooks #51374, at preflight). The
  rule above makes a program's words data unless the program is itself a runner or a shell, and the guard knows a
  program is neither only when `NOT_RUNNERS` names it (`echo`, `printf` and the like). After `env`, an unknown program
  such as `frob`, or any program not on that list, the later words stay judged. So
  `echo x | docker exec ctr frob git config --global x.y z` stays refused, as it is today. This applies to exec and
  run. parallel stays as the bullet above has it.
