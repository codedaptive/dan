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

## Amendment 2 (2026-12-25): three edge shapes, settled so that nothing leaks

- **Who decided:** the designer, on Orc-Dan's decision needed remote-text-edge-shapes (cfbd4744, #54544), from shared's
  tokenizer b5f90b059 (Coord-shared #54543). It takes 1b, 2a and 3b.
- **What changed (SPEC v5.5 §25 step 3).**
  1. *An scp `?` or `#`.* Every remote, the scp form included, drops everything from its first `?` or `#`.
     Amendment 1's "the scp form has neither" is replaced.
  2. *A remote that starts with `/` or `.`* is a local path, as git reads it, and is shown as it is, even with an `@`
     and a `:` in it.
  3. *An `@` in a scheme URL's path.* Everything between `//` and the last `@` is dropped. The one exception is an
     `ssh://` URL with a single `@`, whose plain-name user stays.
- **Why.**
  - *The promise is that no password or token reaches the text,* and a display string loses little by being plainer.
    Each choice trades a rare true shape for a closed leak.
  - *(1)* A repository path holding a `?` or `#` is almost never seen. A token after `?` in an scp remote is a leak
    with nothing on the other side of the scale.
  - *(2)* Git itself reads a remote with a `/` before its first `:` as a local path, so there is no host and no
    userinfo to drop. Reading it as scp would invent a host that is not there.
  - *(3)* A password holding an unescaped `/` cannot be told from a path holding an `@`, so the parser has to pick one
    reading. Dropping up to the last `@` costs a rare `https://host/repo@v1`, which then prints as `https://v1`, and
    it closes Kong's sev 1 shape. Keeping the path `@` would print the password whenever someone writes it
    unescaped.
- **Options not taken.** 1a, keeping the scp query, leaves a token printable. 2b, reading a slash-led path as scp,
  contradicts git. 3a, keeping the path `@`, prints an unescaped password.

## Amendment 3 (2026-12-25): git's own local-path rule, and the query drop covers local paths

- **Who decided:** the designer, on Orc-Dan's decision needed remote-text-local-edges (668f5e96, #54615), from Kong
  via Coord-shared #54613 on shared 7298d13cc. It takes 1a and 2a.
- **What changed (SPEC v5.5 §25 step 3).**
  - A remote with no scheme is a local path when it holds no `:`, or when a `/` comes before its first `:`. Otherwise
    it is the scp form and is scrubbed as one. This replaces amendment 2's "starts with `/` or `.`".
  - The drop from the first `?` or `#` covers local paths too.
- **Why.**
  - *Amendment 2 misread git* (sev 1). It said a remote starting with `.` is local "as git reads it", but git reads
    `.TOK@host:o` as scp: a `:` comes before any `/`. So the spec printed a token that git treats as a user. Taking
    git's own rule means the scrubber reads every remote the way the remote is used.
  - *Every remote means every remote.* A token after `?` in a local path is as printable as one in a URL, and a
    local path holding a `?` is rare enough that dropping its tail costs nothing.
- **Options not taken.** 1b, keeping the `.` rule and scrubbing any `@` before a `:`, is a second rule beside git's
  for the same question. 2b, showing local paths whole, prints a token in `/srv/r?tok=…`.

## Amendment 4 (2026-12-25): one rule for every shape, and an unsettled shape prints less

- **Who decided:** the designer, on Orc-Dan's decision needed remote-text-am3-gaps (66509928, #54693), from Kong and
  the reviewer via Coord-shared #54691 on shared 309c0c8bc. It takes 1a, 2a and 3a, and adds a rule for later shapes.
- **What changed (SPEC v5.5 §25 step 3).**
  1. A local path by git's rule still drops everything up to its last `@`, so `ZQ/x:pw@host:o` prints `host:o`.
  2. In free text, a word that starts with `/`, `./` or `~/` drops everything from its first `?` or `#`. Words with
     no `@` and no scheme stay whole, so `C#` and `#12` are untouched.
  3. The free-text side uses the same git rule as remotes and keeps no slice rule of its own.
  4. A shape the list does not settle is read the way that prints less. The owner records the call in a `Chose:`
     line and adds a row, with no designer turn.
- **Why.**
  - *The promise outranks the shape.* "No password or token reaches any of them" is the rule, and each round of
    shapes asked only which reading keeps it. Every answer in amendments 1 to 3 was the reading that prints less, so
    that is now the rule, and the owner applies it without a designer turn.
  - *Four rounds in one afternoon are ceremony.* Each sent a sev 2 or a latent sev 1 through Orc and the designer
    for a call the principle already made. Rule 4 removes that round trip. Kong and the reviewer still check each
    `Chose:` line.
  - *One rule on both sides* (house rule 1). A second slice rule on the free-text side was amendment 3's option 1b
    in another place, and it is gone for the same reason.
- **Options not taken.** 1b, printing a local path whole, prints `pw`. 2b, leaving free text to remote-shaped words,
  prints `/srv/r?tok=…` in a fault line. 3b, keeping a text-side exception, means two rules for one question.

## Amendment 5 (2026-12-25): free-text path words as built

- **Who decided:** shared, in its `Chose:` lines on remote-text-am4 (a641fd3d7), under amendment 4 rule 4. The
  designer folds them on Orc-Dan #54738 (Coord-shared #54735).
- **What changed (SPEC v5.5 §25 step 3).** In free text, `../` starts a path word beside `/`, `./` and `~/`. A path
  word may also start just after a break mark inside a word: `:`, `(`, `[`, `{` or `=`.
- **Why.** Both readings print less: `../r?tok` and `url=/srv/r?tok` would otherwise print the token. The spec says
  what Dan does, so the built rule goes into its text.
