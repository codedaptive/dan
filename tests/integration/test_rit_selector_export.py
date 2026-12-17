# codechi:test zut
"""The selector export must precede the entire compound command."""
from dan.testsel.kinds import rit_command


def test_export_precedes_the_chain():
    chain = """true && echo "$CODETEAM_RIT_SELECTOR" && sh -c 'echo child'"""
    assert rit_command("unused", "two words", chain) == f"export CODETEAM_RIT_SELECTOR='two words'; {chain}"
