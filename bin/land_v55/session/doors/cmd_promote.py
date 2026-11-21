from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_promote(t: Team, args):
    """Squash integration into one commit on base; merge it down the line. Refuse landing-enabled teams."""
    host.refuse_if_landing(t, "promote",
                      f"Promote with: codeteam-land {t.manifest} promote (Stage 7 now: it takes the newest landing commit "
                      "that passed Stage 6, with every test failure at or before it fixed at or before it)")
    team = host.load_team(t, write=True)
    iw, ew = host.tier_worktree(t, "integration"), host.tier_worktree(t, "exchange")
    host.require_clean(iw)
    recs = team.get("features", {})
    feats = sorted(x for x, r in recs.items() if r["state"] == t.integration)
    if not feats:
        host.sys.exit(f"no features on {t.integration} waiting for {t.base}")
    tip = host.out(t.repo, "rev-parse", t.integration)
    host.require_ready(t, "promote", feats, tip)
    # Orc #6695 (fact 0f3df94a): promote keeps short ids; moot's changelog-from-kong.py reads them.
    body = host.out(t.repo, "log", "--reverse", "--format=%h %s", f"{t.base}..{t.integration}")
    new = host.squash_onto(t, iw, t.base, f"{args.message}\n\nFeatures: {', '.join(feats)}\nPromotes:\n{body}")
    if new is None:
        host.sys.exit(f"{t.base} has moved; merge it into {t.integration} first "
                 f"(git merge {t.base} in {iw})")
    for x in feats:
        recs[x]["state"] = t.base
    team["last_integrate"] = {}
    host.save_json(t.team_file, team)
    host.merge_into(t, iw, t.base)
    host.merge_into(t, ew, t.integration)
    host.backup(t, t.integration, t.exchange)
    host.post(t, t.general, t.builder or t.orc_name(), "PUSHED", host.base_recipients(t),
         f"{t.base} {new[:10]} features {', '.join(feats)}: {args.message}. "
         f"Ready to ship. Lanes run pull-down.")
    for x, a in t.assistants.items():
        # R-2: designers get no automatic message, external or not.
        if not t.managed(x) and a.get("role") != "designer":
            host.post(t, t.assistant_channel(x), t.builder or t.orc_name(), "PUSHED", x,
                 f"{t.base} moved to {new[:10]} (features {', '.join(feats)}); ready to ship")
    print(f"promoted {', '.join(feats)} to {t.base} as {new[:10]}")
