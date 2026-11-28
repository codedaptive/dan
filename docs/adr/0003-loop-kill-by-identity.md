# 0003: How the loop checks identity before stopping a herdr session

- **Date:** 2026-11-28
- **Who decided:** loop (#20593), built under SPEC-gortex-additions item 3 (Bob via Bob-chat-session #20378). Two of
  the choices were put to Orc-Codeteam-jj and accepted (#20566): the herdr server's bootout and the adoption of older
  sessions. They were written first as loop's v2/DECISIONS entries 5555-5560, which the 2026-11-28 freeze drops.
  Written into the spec by Designer-CodeteamJJ (Orc #20588).
- **What changed in the spec:** SPEC-gortex-additions item 3 gains "How the loop applies it to herdr sessions", with
  nine points:
  - how identity is read (herdr's foreground process group and libproc's start time);
  - when it is recorded (`identity_owed`, `START_GRACE_S` 120 s);
  - that every stop checks before any key;
  - what a failed check does;
  - that sessions record no lock;
  - the guarded bootout of the herdr server's job;
  - the adoption of sessions started before the change;
  - where the tests sit;
  - what was not chosen.
- **Why:**
  - Item 3 says what must be true, not how a herdr session's process is found or when its token can be taken. Those
    are loop's choices, and the spec now holds them, so a later change is made in one place.
  - The adoption rule lets sessions that were running at the switch be stopped safely, without a restart of every
    team, while keeping item 3's refusal of a stop with no identity.
- **Not chosen:** `ps -o lstart`, `sysctl kinfo_proc`, the process name, the pane's `shell_pid` and psutil, for reading
  identity. Also not chosen: recording a process born before its session's start.
