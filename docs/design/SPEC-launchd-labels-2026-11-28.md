# Launchd job labels

Designer-CodeteamJJ, 2026-11-28. codeteam is open-source software, so no component, label, path or name carries a
person's name (Bob, 2026-11-21). This file covers how codeteam names its launchd jobs and how a job moves from the
old prefix to the new one.

## 1. The prefix
1. Every launchd job codeteam installs has a label that starts `com.codeteam.`. This covers:
   - the landing, recheck and validation runners;
   - the build-queue runner and its watchdog;
   - the herdr server;
   - the ssh-agent link;
   - any job added later.
2. The old prefix is `com.bob.`. Code reads it only for two things: the readers' match under both prefixes (section
   2) and the move (section 3), until section 5 drops it. No job is installed under it.
3. Both prefixes are defined in one place, `share/codeteam_runner_jobs.py`: `LABEL_PREFIX` (`com.codeteam`) and
   `OLD_LABEL_PREFIX` (`com.bob`). Code that names a label imports them and never writes either string out. A plist
   file in `share/` holds its label as text, so its file name and its `Label` key use the new prefix.
   - The build-queue runner's plist is not kept in `share/`. launchd does not expand `~`, and the plist names paths
     under the machine's home, so `codeteam-buildq install` generates it from that home when it installs the job
     (Bob, 2026-12-01, creator #22505 (3)). Its label comes from `LABEL_PREFIX`, and it is installed in
     `~/Library/LaunchAgents` (section 3).
4. Only the prefix changes. Each label keeps the rest of its name, so `com.bob.codeteam-land.<team>` becomes
   `com.codeteam.codeteam-land.<team>`.

## 2. Reading a label
1. Code that finds, checks or restarts an installed job matches its label under both prefixes, so a job still
   installed as `com.bob.` is found.
2. When the same job is installed under both prefixes, the reader takes the `com.codeteam.` one.
3. `LABELS` in `share/codeteam_runner_jobs.py` holds the landing, recheck and validation labels under both prefixes.

## 3. Installing a job
1. An install that loads a job under `com.codeteam.` first boots out the same job under `com.bob.`, then removes its
   plists from the folder that job's plist is installed in, then loads the new one. This way no team runs two copies of
   a runner. The folder depends on the job:
   - the herdr server: `~/.local/state/codeteam2/launchd`;
   - every other job: `~/Library/LaunchAgents`.
2. The old plists are removed whether or not the bootout worked: every plist in that folder whose `Label` is the old
   label, whatever its file name, and the file named after the old label. A failed bootout is checked once with
   `launchctl print`, and the old job counts as not loaded only when print finds none. When it is still loaded, the
   new job is not installed and the install says so, so no team runs two copies. The herdr server's old job is also
   printed before its bootout (SPEC-gortex-additions-2026-11-28 item 3, point 6). A bootout that then fails takes
   the check above as well: while the old job is still loaded, the server is not started and it says so.
   - An install makes that check before it boots out any job, so an install that is refused leaves the job that was
     running loaded.
   - An install that is refused, or whose load of the new job fails, leaves no new plist installed, so nothing
     half-installed loads at login. It exits non-zero and names why.
   - A load that fails comes after the bootouts, so the job it was to replace is no longer running then.
3. **Old build-queue jobs under other labels** (Orc-Codeteam-jj #23183, from creator #23167 and buildq #23182). The
   build-queue runner and its watchdog run once per machine, and an old one can carry a label that item 1's swap of
   the prefix does not give: on 2026-12-01 this Mac's old runner was `com.bob.codeteam-jj-buildq`, so it stayed up
   beside the new `com.codeteam.codeteam-buildq` until creator booted it out by hand. Their installs therefore retire
   two kinds of `com.bob.` job:
   - the job whose label is the new label with the old prefix, whatever program it runs, as item 1 says;
   - every other `com.bob.` job whose installed plist runs this checkout's program for that job
     (`bin/codeteam-buildq` for the runner, `bin/codeteam-watchdog` for the watchdog), whatever the rest of its
     label. A `com.bob.` job that runs another checkout's program is left alone: it belongs to that checkout.
   Each is retired as item 1 retires a job: booted out, checked as item 2 says, and its plist, the file it was found
   in, removed.
4. After land's installers publish (section 4.1), creator reinstalls each team's jobs under `com.codeteam.`. That is
   team setup, which belongs to creator.

## 4. How the switch lands
1. **Readers first, then installers, each zone as its own order** (Orc-Codeteam-jj #28591). A reader matches both
   prefixes (section 2), so it is safe alone before any job moves. An installer that published before a reader would
   install a `com.codeteam.` job that the reader, still on the old prefix, misses. So every zone's readers publish
   before land's installers, and a zone whose own installer and readers go together (buildq, loop) switches both in
   its one order.
   - Shared, buildq and loop published as members of the set `launchd-label-neutral` (Orc-Codeteam-jj #22885).
     Runtime's readers follow as a plain order (runtime #28589), then land's installers (Orc-Codeteam-jj #28503).
   - This replaces the one set written on 2026-11-28: no landing set can be named on a team whose history is
     `ccwuji` (SPEC-branch-flow-v5.5 §17), and the readers' double match gives what the set was for.
2. The ssh-agent link's plist is renamed to `share/com.codeteam.ssh-agent-link.plist`, and its `Label` key changes
   with it, in shared's order.
3. Zonetool's order updates `zone/docs/INTERFACE.md` so it names the new labels, and adds one CHANGELOG line.
4. Buildq's order updates `zone/docs/build-queue.md`, which buildq owns, so that its label line names the new
   prefix, and its plist line names the plist `codeteam-buildq install` generates in `~/Library/LaunchAgents`
   (section 1.3), not a file in `share/`.
5. Dated reports and CHANGELOG history stay as written.

## 5. Dropping the old prefix
1. A later order removes `OLD_LABEL_PREFIX` and every match on it, once no `com.bob.` job is installed on the machine.
   Until then, section 2's double match stays.

## 6. Not chosen
1. **Readers that match only the new prefix.** Every job still installed as `com.bob.` would then be missed until
   creator reinstalled it, and a runner check would report a team's running runner as missing.
2. **Publishing the shared names before the readers.** Once `LABELS` used the new prefix, the runner checks would look
   for jobs that land still installed under the old one.
