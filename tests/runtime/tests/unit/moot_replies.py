import json

def timeline(completeness, *facts):
    return json.dumps({"result": {"structuredContent": {
        "meta": {"completeness": completeness, "effect": "read"},
        "data": {"facts": list(facts)}, "surface_version": "v2", "tool": "moot_fact_timeline",
    }}}).encode()


EMPTY = b'{"result":{"structuredContent":{"data":{"facts":[]}}}}'
OK = b'{"result":{"structuredContent":{"data":{}}}}'
FULL_PAGE = json.dumps({"result": {"structuredContent": {"data": {"facts": [
    {"fact_id": str(day), "subject": "lanes", "predicate": "decided", "object": f"day {day}", "state": "active",
     "event_time": f"2026-{1 + day // 28:02d}-{1 + day % 28:02d}T00:00:00Z"}
    for day in range(100)
]}}}}).encode()
