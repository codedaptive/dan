# 0034: The landing tool approves squashes; model reviews run after publish

- **Date:** 2026-12-01
- **Who decided:** Bob, 2026-12-01, through creator #22485 (required), from creator's inventory
  `~/dev_docs/forge-design/kong-scripted-checks/INVENTORY.md`, which Bob approved in all three phases. Written into the
  spec by Designer-CodeteamJJ.
- **What changed in the spec:**
  - SPEC-branch-flow-v5.5 gains §21, "Approval by the landing tool". On a team whose manifest turns it on:
    - the landing tool approves a squash when it would merge onto integration cleanly and, on a ccjin team, when
      `ccjin proven` passes for its zone's unit and zone checks. It then sends Nagatha the READY, and no seat holds the
      squash;
    - after each publish, it runs the scripted checks (cctao's security check and loosened-rule check, Tessera's
      changed public symbols checked for their docs, and spec authors against the team's list), then up to three short
      headless model reviews (spec conformance; spec consistency, only when a spec file changed; and security
      judgement). It removes duplicate findings and files each one as fix-forward by §9 step 7's rules;
    - the Kong seat keeps only answering questions and raising security findings. Comment fixes and misfiled tests
      become fix-forward work for the zone's coordinator;
    - test selection comes from `ts affected`, or ccjin's declared coverage on a ccjin team. `layer_violations.py`
      retires once each team's rule file carries its layer rules.
  - The squash and approval stage (§7) says §21 takes the place of steps 2 to 5 on such a team. §8 step 1 and the §12
    G6 row say Nagatha makes the resolution of a Cargo or shared-list conflict there. The §12 G5 row names both forms.
  - SPEC-tatertot-stage5's G5 entry says what the tool asks of ccjin.
- **Why:** Bob: "no model decides whether a squash lands." Every check Kong makes before a landing is either answered
  by a tool (the merge check, ccjin, cctao, Tessera, commit authors) or is a model's judgement. A judgement only files
  findings, and a finding is fix-forward, so it can run after the publish without holding anything.
- **The designer's readings, for Bob to confirm:**
  - `ccjin proven` at approval covers the zone's unit and zone checks only. Integration checks run at G7, on the
    merge, so none can be proven before it, and a whole-squash `proven` would never pass.
  - A conflict only in `Cargo.toml`, `Cargo.lock` and shared list files counts as clean for approval, since Bob's
    #22158 and #22176 never send one back. Nagatha resolves it at G6, because no review comes before.
  - The trial is a manifest setting, creator's to set, whose name is the orchestrator's: mortar first, then each team.
  - Test selection and `layer_violations` change with each team's switch, since `ts affected` needs Tessera on that
    team.
- **Not changed:**
  - Nagatha's review after landing (§9 step 6) stands; Bob's request does not mention it.
  - The orchestrator's `land-hold` (§8) stands. Bob's "no seat holds a squash" is about approval; whether a hold by
    the orchestrator also goes is for Bob.
  - The request leads' `spec-guard-check` (Bob's point 5).
  - Where code belongs: Tessera's "callers all outside its folder" query comes after Ting milestone 1 (the inventory's
    phase 3).
- **What it replaces:** on a team that turns it on, Kong's review at G5 (§7 steps 2 to 5), including review by
  fix-forward and Kong's own doc, comment and test-mover fixes.
- **Later the same day** (Orc-Codeteam-jj #22487, five points the build orders need; the designer's calls):
  - **The switch:** `[land] approval = "scripted"`, set by creator. Unset, Kong's review stands. `review =
    "fix-forward"` does nothing there.
  - **The briefs:** one file per review in land's walls, read by the runner. Every run gets the squash's diff, its
    zone, the finding line form and the severity scale, and may read the published tree. Conformance also gets the
    spec paths. Consistency runs only when a spec file changed, and checks the changed lines against the rest.
    Security also gets cctao's security findings. A failed or unreadable run is named in the landing record, and
    nothing is filed for it.
  - **Severity and batching:** 1 to 3, as `codeteam-land finding` takes it. A cctao security error is 1 and a warning
    3. A loosened rule is 2, a spec changed by a zone off the list is 2, and a public symbol changed without its doc
    is 3. Severity 3 is batched by §9 step 7 (one order per zone per day), 1 and 2 are one order each, and nothing is
    dropped. Two findings at one file and line become one, keeping the higher severity.
  - **The spec-author list:** `[land.review] spec_authors`, a list of zones. Every commit here carries one git
    author (bob@codedaptive.com), so the squash's zone is the only author the check can read. With no list, the check
    does not run. `spec_paths` defaults to `docs/spec/` and `docs/design/`, the two homes the product rules name.
  - **The co-change script:** land keeps it beside its interface check (`bin/land_v55/core/interface_changes/`),
    reading pairs from `[land.review] co_change` in the form a cctao co-change rule will take. When cctao has the rule,
    the pairs move into the team's rule file and the script goes.
  - **Not chosen:**
    - Dropping low findings below a threshold. Bob said they are batched, not dropped.
    - Commit authors as seats. Nothing records a seat as the author.
- **Also later** (runtime #22499, Orc-Codeteam-jj #22501): §21 step 1 now says the `review` setting changes nothing on
  a scripted team, whether it is unset (send-back) or `"fix-forward"`, since no seat reviews before the landing.
  `approval = "kong"` reads as unset. No row was added to §11: that section holds jj's own config, not manifest keys,
  and §21 defines its keys where they are used, as §7 step 3 does for `review` and §20 for `lane_shared`.
