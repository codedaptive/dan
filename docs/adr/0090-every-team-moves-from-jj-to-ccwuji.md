# 0090: Every team moves from jj to ccwuji, in one drain, manifest by manifest

- **Date:** 2026-12-07
- **Who decided:**
  - Bob decided the move itself, through creator #25933 (priority 1, required): codeteam-jj's milestone is "the move
    from jj to ccwuji, for every team at once". That replaces PLAN-finish-wuji step 6's one team at a time.
  - Orc-Codeteam-jj asked (#25955) what no document settled: the order of the steps and who runs each, whether the
    default history changes in code or per manifest, and how role text and hooks follow.
  - The designer answered from the documents below. The one part that is Bob's, the publishes Wuji's evidence rule
    would refuse, stays his question (Q-ccwuji-evidence), and the move waits for it.
- **What changed in the spec:**
  - SPEC v5.5 §11, new paragraph "Moving every team from jj to ccwuji", eight steps:
    1. what comes first;
    2. the drain to a quiet point;
    3. creator moves each manifest;
    4. the landing script's repository setup;
    5. the words each session works from;
    6. each team's first landing and the way back;
    7. the one landing that removes jj;
    8. creator deletes `.jj`.
  - §11's line on milestone 7 now cites fact 2bc1afbf and creator #25933.
  - "What waits for Bob" names the six teams that run no ccjin and the question's ID.
- **Why:**
  - **The steps are the switch already written.** Designer-Mortar wrote how a v5.5 jj repository becomes a Wuji one
    (`M9-jj-to-mr-map.md`, "The switch"; answered for this team's #4823): drain to the quiet point, stop jj, init
    from the manifest, guard install, folders, a first landing end to end, and a way back. The paragraph keeps those
    steps and adds two things: every team drains together, and jj leaves the code once every team has moved.
  - **Why the drain goes to a quiet point.**
    - No Wuji verb takes in a jj folder.
    - Kong's approvals name jj change IDs.
    - A jj squash is the zone's bookmark rewritten, so it has no Wuji trailers, and `ccwuji land` refuses a squash
      without its Wuji-Zone trailer.
    - With nothing in flight, nothing has to be carried across. Designer-Mortar's note says "the quiet point is the
      safe one".
  - **History per manifest, not by the code's default.** Each publish of codeteam-jj deploys to every team at once
    (product rules), and the manifests are creator's. A default changed in code would move every team at that publish,
    before its drain and its Wuji setup. Creator moves each team the moment its check is clean. The move is still one
    window for every team: no team starts until every team's code has published, and the window ends when the last
    team has moved.
  - **The words follow history until jj leaves.** Teams on jj and teams on ccwuji run from the same live main
    while the move is open, so the role text, agent files and hooks must match each team's history at that moment.
    A session keeps the words it started with, so the jj wrapper on its PATH refuses for a team that has moved. Jj
    must not run in a moved repository (§11: such a team "runs no jj"), and the refusal names the ccwuji form.
  - **What comes first.**
    - Bob's answer: §11 already holds every team's move for it.
    - Wuji's six verbs: §3, §4, §17 and §22 need them, and creator #25933 says "Wuji builds it first". The sixth, a
      fold of a lead's fixes into the request's own commits (`jj absorb`'s equivalent), was added the same day on
      Coord-runtime #26006. PLAN-finish-wuji step 6 has Wuji build it if leads use `jj absorb`, and the session
      transcripts held about 3,300 such commands across 11 teams.
    - codeteam's own set, its use of the six verbs included: until it publishes there is no ccwuji path to move
      onto, and a team moved before the set uses them would run a path short of §3, §17 or §22. Before that, a
      partial ccwuji path in the code harms nobody, since no team runs it (added the same day, on shared's #25965:
      its join and cut take partner zone tips until gap 1 is built).
  - **No weaker check.** Every gate stays. The move adds Wuji's evidence and guard, and each team's first landing on
    ccwuji runs end to end.
- **Not chosen:**
  - **Changing the default in code in one landing:** it moves every team the instant it publishes, drained or not.
  - **Changing the role text in one landing:** sessions of teams still on jj would be told to type ccwuji.
  - **Carrying open request folders across:** no Wuji verb adopts a jj folder. Copying each request's diff into a new
    Wuji folder by hand is new machinery, and the drain avoids it.
  - **One team first, as a canary:** Bob replaced one team at a time with every team at once. Each team's first
    landing and its way back cover a failure.
  - **Keeping jj's code until a later milestone:** milestone 7 is done only when jj is called nowhere (fact
    2bc1afbf).
- **Known limit:** the drain stops new work on every team until its quiet point. Work parked by creator #25933 keeps
  that short on codeteam-jj; other teams' drains take as long as their open requests do.

Later, on 12-08 (Coord-land #27050, from m7-setup-folders): a running ZIT stops the setup's folders step. Step 4
removed every jj zone folder without checking for a ZIT running in it. Now the setup takes each zone's ZIT lock
without waiting and holds it until that zone's folder is made again. A held lock is named, and nothing is removed.
This is §9's rule for moves, applied to the setup. I chose to stop rather than wait because the setup runs inside a
team's first ccwuji command, and the next command tries the setup again. That is my reading.

## Note, 2026-12-09: the jj config file goes with the jj removal (shared #28626)

- **What changed in the spec.** §11's opening paragraph now says, in the past tense, that jj's settings lived in a
  team config file named by JJ_CONFIG, with a team XDG folder for jj. Once the jj removal publishes (step 7), no
  call sets either: ccwuji reads neither, and no tool needs the config file or passes it on.
- **Who decided.** Kong found the old line stale while approving shared's jj-tail round 1 (#28625), after the
  designer told shared to stop requiring the file (#28578). The designer wrote the line while Bob is away.
- **Why.** §11 step 7 removes every jj path in shared, land and zonetool, and the config file was jj's only.

## Note, 2026-12-09: step 7 takes step 4's jj-folder removal with it (Coord-land #28639)

- **What changed in the spec.** §11 step 7 gets "Step 4's removal of the jj folders goes too". The jj removal deletes
  the setup's code that removes jj zone and integration folders, since it is a jj path. A team left out of step 7's
  count that later runs under ccwuji has its jj folders removed by creator when it is moved, before its first
  ccwuji command. `.jj` stays until step 8.
- **Who decided.** Kong read step 4 ("each jj zone and integration folder is removed ... `.jj` stays") as still
  needing land's `ccwuji_folders.py`, which land deleted on Orc's order (#28577). Coord-land picked step 7. The
  designer agreed and wrote the line while Bob is away.
- **Why.** Step 4 is each team's one-time setup, and step 7's condition is that every counted team has landed on
  ccwuji, so each has run it. Creator counted the halted teams out and said any of them restarting is moved by
  creator first (#27844). Team setup is creator's, so their folders are too. "`.jj` stays" is about the
  repository's `.jj`, which nothing here touches.
