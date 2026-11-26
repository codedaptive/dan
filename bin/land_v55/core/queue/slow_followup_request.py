# slow_followup_request: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def slow_followup_request(team, entry: dict) -> str:
    """The REQUEST that routes a slow-tests follow-up to its zone as a work order (R-26). A follow-up that went to
    the work order's own zone, not the slowest step's, says why (D548)."""
    source = entry["from"]
    slowest = step_owner(team, entry["steps"][0]["step"])
    why = ("" if slowest == entry["zone"] else
           f" Its slowest tests are zone {slowest}'s, which holds no file this landing changed, so the follow-up is "
           "this work order's zone's: find what in its change made the landing reach that far.")
    return (f"SLOW TESTS FOLLOW-UP {entry['id']} | zone {entry['zone']} | ran in {source['wo']} at Stage "
            f"{source['stage']}, commit {source['commit'][:10]} | tests ran {entry['total_s'] / 60:.1f} min of run "
            f"time (R-35 limit 15) | slowest: {slowest_steps(entry['steps'])}.{why} Route it as a work order: find "
            "why these tests take that long and write it up in a report; the team's designer reviews it and takes it "
            f"to Bob if it needs a rule change. Land it with codeteam-land {team.manifest} land <wo> --fixes "
            f"{entry['id']}, which closes the follow-up. Nothing is held.")
