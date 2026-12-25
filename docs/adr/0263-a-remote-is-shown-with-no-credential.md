# 0263: A remote is shown with no credential

- **Status:** accepted. Shared builds it in `dan.model.without_credentials` as Orc-Dan's interim (#53660), which
  this matches, plus the query and fragment rule. Loop's `branch_lines.py:30` and `:34` read it.
- **Date:** 2026-12-25
- **Who decided:** the designer, on Orc-Dan's decision needed 10e4f28a (remote-display, #53637), from Kong's question
  via shared #53620. Coord-shared found the https gap and Orc-Dan tightened it (#53660). Director-Dan (#53661) asked
  that no credential reach patrol mail.

## What changed in the spec

**§25 step 3, a new bullet "How a remote is shown".** Every remote URL Dan prints goes through
`dan.model.without_credentials`. That covers patrol mail, the BRANCHES lines, fault lines and `branch-audit`.

| Form | Shown |
|---|---|
| `http://`, `https://` | no userinfo at all (user and password), no query, no fragment |
| `ssh://`, scp form `user@host:path` | a lone user kept, any password dropped; both forms print alike |
| any other scheme with userinfo | no userinfo |
| a local path | as it is |

## Why

- **A token can sit in the user slot of an http URL.** GitHub and others accept `https://TOKEN:x-oauth-basic@host`
  and `https://x-access-token:TOKEN@host`. So Orc's first pick, "keep the user, strip the password", would print a
  token in the first form. Dropping all http userinfo closes that.
- **An ssh user is an account name, not a secret.** ssh authenticates by key. Keeping `git@` or `bob@` tells the
  reader which login the remote uses, which matters when two remotes differ only there. So ssh and the scp form keep
  it, and both print alike.
- **The query and fragment.** Some hosts take `?access_token=` in the URL. Dropping both costs nothing, since a git
  remote never needs them to be recognised.
- **One function** (house rule 1). Mail, patrol and the audit print remotes in more than one place, and only one
  stripper can be proven complete.

## Options not taken

- **(a) as first sent: keep the user everywhere and strip only the password.** It leaks the token in
  `https://TOKEN:x-oauth-basic@host`.
- **(b) strip all userinfo everywhere.** It is safe, but it loses the ssh login, which is not secret and is sometimes
  the only difference between two remotes.
- **(c) host and path only.** Same loss as (b). It also hides the scheme, so an http mirror and an ssh one look alike.

## Amendment 1 (2026-12-25): every scheme drops its query and fragment, and an ssh user must be a plain name

- **Who decided:** the designer, on Orc-Dan's decision needed remote-text-scheme-and-user (#54298), from Kong's two
  points on shared's scrubber (Coord-shared #54293). It takes Orc's pick: yes to both.
- **What changed (SPEC v5.5 §25 step 3, "How a remote is shown").**
  - Every URL with a scheme drops its query and its fragment, not only http and https. The scp form has neither,
    since what follows its colon is a path.
  - An `ssh://` or scp user is kept only when it is a plain name: 1 to 32 characters, a lowercase letter or `_`
    first, then lowercase letters, digits, `_`, `-` or `.`. Any other user is dropped.
- **Why.**
  - *A token can sit in any scheme's query.* `git://host/repo?token=…` would print its token under the first
    text, which dropped the query for http and https alone. Dropping the query and fragment everywhere costs
    nothing a remote needs to be told apart.
  - *An ssh user slot can hold a token.* The first text kept the user because an ssh login names an account. That
    holds for an account name, not for whatever is written there (`ssh://ghp_…@host/repo`). The plain-name test is
    the portable POSIX account name, with the 32-character cap Linux uses. Account names pass it (`git`, `deploy`).
    GitHub and GitLab tokens fail it, being longer, mixed case, or both.
  - *Both changes only remove more.* Neither hides anything the first text's reason for keeping a user still covers.
    So both are the designer's call within this ADR, and they need no ruling from Bob.
- **Options not taken.**
  - *Drop every ssh user.* That loses the account name, which is sometimes the only difference between two remotes.
    Option (b) above was turned down for the same reason.
  - *A list of known token prefixes* (`ghp_`, `glpat-`). It would need upkeep and would miss any new prefix. The shape
    test needs neither.
