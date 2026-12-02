# 0040: The build-queue installs retire old jobs found by their program, not only by label

- **Date:** 2026-12-01
- **Who decided:** Orc-Codeteam-jj #23183, on buildq #23182, after creator #23167 found two build-queue runners
  running on this Mac. Written into the spec by Designer-CodeteamJJ.
- **What changed in the spec:** SPEC-launchd-labels §3 has a new item 3. The build-queue runner's install and the
  watchdog's install retire two kinds of `com.bob.` job:
  - the job whose label is the new label with the old prefix, whatever program it runs, as before;
  - every other `com.bob.` job whose plist runs this checkout's `bin/codeteam-buildq` or `bin/codeteam-watchdog`.
  A job that runs another checkout's program is left alone. Each is booted out, checked as §3.2 says, and its plist
  removed. The old item 3 (creator reinstalls each team's jobs) is now item 4.
- **Why:** the old runner on this Mac was `com.bob.codeteam-jj-buildq`. Retire-first looked only for
  `com.bob.codeteam-buildq`, the new label with the old prefix, so it missed that runner. Two runners came up until
  creator booted the old one out by hand (creator #23167, 21:30).
- **The designer's calls:**
  - The rule covers only the build-queue runner and its watchdog. They are the jobs that run once per machine, and
    the only ones known to carry an older, team-suffixed label. Each team's own runners keep item 1's rule.
  - "This checkout's program" decides whose job it is, so a second checkout's job on the same machine is never
    retired by this one.
  - The plist removed is the file the job was found in, not a file named after the label.
- **Not chosen:** retiring every `com.bob.` job that mentions the build queue, whatever checkout it runs. That would
  stop another checkout's runner.
