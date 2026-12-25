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
