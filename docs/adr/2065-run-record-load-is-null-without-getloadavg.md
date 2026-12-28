# 2065: The run record's load keys are null without os.getloadavg

Date: 2026-12-28. Decided by: the designer on Coord-zonetool's pick (#15499, answered #15500); built by zonetool's
Windows ports; recorded as fix-forward zqkwtoxs#2 (Orc-Dan2x #15687).

## What changed

zone/docs/SPEC.md's run-record table: `load_at_start`, `load_at_end` and `load_mean` are numbers or null. They are
null where `os.getloadavg` does not exist, which is Windows.

## Why

Windows has no `os.getloadavg`. A `0.0` would read as an idle machine, which is false. The keys feed only the
record and no decision, so null costs nothing and says plainly that there was no reading.
