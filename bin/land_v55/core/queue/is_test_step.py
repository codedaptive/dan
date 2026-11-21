# is_test_step: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def is_test_step(name: str) -> bool:
    """True for a zone's test step ("tests <zone> (...)"), a calling zone's RIT step ("rits <zone> (...)", D491) or
    a repo test folder ("unit tests (tests/unit)") (R-26; RIT steps since Orc-Codeteam-jj #4501, D521)."""
    return name.startswith(ZONE_TEST_PREFIXES) or re.fullmatch(r"\S+ tests \(.+\)", name) is not None
