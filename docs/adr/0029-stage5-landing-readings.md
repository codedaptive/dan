# 0029: Stage 5 landing: the findings count, G7's check steps, and the READY on approve

- **Date:** 2026-11-30
- **Who decided:** Designer-CodeteamJJ, on Orc-Codeteam-jj's request (#22220). The request came from land's
  stage5-landing order (land #22214), which built these readings. Milestone M12.
- **What changed in the spec:**
  - SPEC-tatertot-stage5 §4, item 5.3: "counts each kind" now names the three counts on a ccjin team:
    - findings that name a receipt;
    - findings that say `none`;
    - findings recorded without the field.

    A sent-back round's findings carry no receipt field and are not counted.
  - SPEC-tatertot-stage5 §2, G7: `ccjin run` takes the place of zone-tool's test steps only. G7's compile and check
    steps run beside it as before.
  - SPEC-branch-flow-v5.5 §7 step 5: the approval itself sends Nagatha the READY (land's rider, from Tessera #17842).
    With Kong's fix still to fold (`approve --with-fix`), the READY goes at once, says the squash lands once the fix is
    folded, and the landing holds it until then. Before, the step had Kong tell her after the fold.
- **Why:**
  - **The count.** "Each kind" left open what the kinds are. The field takes a receipt id or `none`. Older findings,
    and any recorded without the flag, have no field, and counting those apart keeps them from passing as `none`.
  - **G7's check steps.** The spec's G7 named only `ccjin run`. Until the team's check files declare the compile and
    check commands as integration checks, dropping those steps would leave a ccjin team with a weaker G7 than before.
    Stage 5 changes who keeps the test record, not what G7 proves.
  - **The READY.** Approved with a fix is still approved. The landing already holds such a squash until the fold
    (v5.5 §7 step 3), so telling Nagatha at once costs nothing and saves a step.
- **Not changed:** G9 on a remote tier. v5.5 §10 step 1 already lets G9 run on alphaLLM or the team's local tier.
  Only the local tier is built for ccjin teams so far, and M12's done condition needs one team's G9, which the local
  tier gives. The remote tier is on Bob's next review.
