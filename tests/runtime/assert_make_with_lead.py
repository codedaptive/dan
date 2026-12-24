import re


def assert_make_with_lead(lines):
    walls = next(line for line in lines if "every agent you start" in line)
    assert "on the lead's granted turn" in walls
    assert "normally through its test-runner" in walls
    assert "never run tests or checks of their own" in walls
    for line in lines:
        if re.search(r"make zone-(test-one|check|test(?![-\w]))", line):
            assert "the lead" in line.lower()
            assert "test-runner" in line
            assert not re.search(r"\b(writer|coder)s? (may|can|also|will|runs?|starts?)\b", line)
