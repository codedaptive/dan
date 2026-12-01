# 0033: A lane that lists jin_checks is named by its ids

- **Date:** 2026-12-01
- **Who decided:** Designer-CodeteamJJ, on Orc-Codeteam-jj's request (#22298), from runtime's owns-lane-jin-checks
  (runtime #22293), for milestone 12.
- **What changed in the spec:** SPEC-tatertot-stage5 §1, under "The form is a lane's":
  - a lane whose manifest entry lists `jin_checks` is named by those ids, whatever its path, even a folder zone with
    a `jin.toml` of its own;
  - such an entry also has a `name` key.
- **Why:**
  - §1 gave two forms, folder zones by path and owns zones by ids, but did not say which form a folder zone takes when
    its entry also lists `jin_checks`. Listing the ids is the lane's own declaration, so it decides.
  - Three zones already build it this way: runtime's render, zonetool's `ccjin_selector` and land's `ccjin_zit`
    (batch F) all name such a lane by its ids.
  - The `name` key is there because the reader (zonetool's `lane_jin_checks`) finds a lane by its `owns`, else by its
    name. An entry with neither could not be found, and runtime's `sync_lanes` refuses one on a ccjin team.
- **Not chosen:** naming such a folder zone by its path and ignoring its `jin_checks`. A declared list that no gate
  reads would be wrong without anyone noticing.
- **What it replaces:** nothing. §1 did not cover the case.
