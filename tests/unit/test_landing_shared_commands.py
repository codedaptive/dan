import pytest
from landing_cases import memory


@pytest.mark.parametrize(
    "inherited,sep,expected",
    [
        ("/usr/bin:/bin", ":", [
            "/repo/bin", "/repo/v2/bin", "/home/user/.cargo/bin", "/opt/homebrew/bin",
            "/home/user/.local/bin", "/usr/bin", "/bin",
        ]),
        ("", ":", [
            "/repo/bin", "/repo/v2/bin", "/home/user/.cargo/bin", "/opt/homebrew/bin",
            "/home/user/.local/bin", "", "/usr/bin", "/bin",
        ]),
        ("/x/bin:/usr/bin", ":", [
            "/repo/bin", "/repo/v2/bin", "/home/user/.cargo/bin", "/opt/homebrew/bin",
            "/home/user/.local/bin", "/x/bin", "/usr/bin", "/bin",
        ]),
        ("/opt/homebrew/bin:/repo/bin:/y", ":", [
            "/repo/bin", "/repo/v2/bin", "/home/user/.cargo/bin", "/opt/homebrew/bin",
            "/home/user/.local/bin", "/y", "/usr/bin", "/bin",
        ]),
        (r"C:\Program Files\Git\cmd;C:\Users\u\.local\bin;C:\windows\system32;C:\windows", ";", [
            "/repo/bin", "/repo/v2/bin", "/home/user/.cargo/bin", "/home/user/.local/bin",
            r"C:\Program Files\Git\cmd", r"C:\Users\u\.local\bin", r"C:\windows\system32", r"C:\windows",
        ]),
        (None, ";", [
            "/repo/bin", "/repo/v2/bin", "/home/user/.cargo/bin", "/home/user/.local/bin",
        ]),
        (None, ":", [
            "/repo/bin", "/repo/v2/bin", "/home/user/.cargo/bin", "/opt/homebrew/bin",
            "/home/user/.local/bin", "/usr/bin", "/bin",
        ]),
    ],
    ids=["posix-defaults", "empty-path", "inherited-first", "deduplicate", "windows-path", "windows-none", "posix-none"],
)
def test_tool_path_preserves_first_occurrence(inherited, sep, expected):
    from dan.landing.shared.commands import tool_path

    assert tool_path(memory(), inherited, sep=sep).split(sep) == expected
