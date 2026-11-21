# lane_test_key: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def lane_test_key(zone: str, group: str) -> str:
    """The record key of a lane's own test command. A group other than unit adds zone.mk's ` test-group=<group>`
    word (ZONE_TEST_GROUP_KEY), so an integration run is a group record that never counts as unit evidence."""
    return f"lane {zone}" + (f" test-group={group}" if group != "unit" else "")
