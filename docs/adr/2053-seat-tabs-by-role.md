# 2053: Seat tabs by role, Bob's layout

Date: 2026-12-27. Decided by: Bob, through creator (#13299).

## What changed in the spec

herdr-core §12.1: the tabs are `Leads` (Director, designer), `Orc` (orchestrator, Backporter), `Staff` (spec guard,
integration builder, security reviewer), `Team` (the loop's terminal) and one per lane. Tabs are named by role; the
orchestrator's tab no longer takes its display name, and the integration builder moves from the orchestrator's tab to
`Staff`. `tab_of` stays the one rule.

## Why

Bob gave the layout explicitly before the Herdr team view is built; the earlier text put the integration builder
beside the orchestrator and named a tab by persona.
