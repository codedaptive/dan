# 0249: `zone-tool covered` reads `ccjin proven`

- **Status:** accepted. To be built by zonetool (finding wtuvkumo#96).
- **Date:** 2026-12-24
- **Who decided:** the designer, on zonetool #50579 via Orc-Dan #50589 (MOOT decision fact on
  zonetool-covered-no-status-verb).

## What changed in the spec

zone/docs/SPEC.md, "Reading the proof": `zone-tool covered` reads `ccjin proven --level unit --zone <zone> --json`
in place of `ccjin status --level unit <zone>`. On an owns lane the zone is the lane's zone. Exit 0 when the zone
holds at the unit level for the code now, 1 when it does not, and 2 when ccjin cannot start or its answer cannot be
read. The nameless-lane refusal and push-up's record door are unchanged.

## Why

- **`ccjin status` is gone.** Jin 2.0 has no `status` verb (SPEC v5.5 §1: "Covers, levels, `--fresh`, `ccjin run`,
  `ccjin status` and `ccjin checks` are gone"). cjin 2.0.17's help lists `prove`, `proven`, `tests-for`, `forget`,
  `new-test`, `init`, `show` and `prune`.
- **`proven` is the same question.** `covered` asks whether the unit tests hold on the code as it stands, with no
  run. `ccjin proven --level <word> [--zone <name>]` answers exactly that from stored results and writes nothing.
- **No wait on Jin.** The other option, waiting for Jin to ship a status verb, would hold a finding open for a verb
  Jin's spec removed on purpose.
- **This is not a change of behaviour.** It names the Jin 2.0 reader for a question the spec already asks, as
  zone/docs/SPEC.md already says the Jin 1 steps hold for no team, so it needs no ruling from Bob.
