"""Text hunks and Git literal binary blocks for simulated worktrees."""
import base64
import difflib
import zlib

from .git_objects import oid


def _literal(data):
    compressed = zlib.compress(data)
    lines = [f"literal {len(data)}\n".encode()]
    for i in range(0, len(compressed), 52):
        block = compressed[i:i + 52]
        n = len(block)
        lines.append(bytes([n + (64 if n <= 26 else 70)]) + base64.b85encode(block, pad=True) + b"\n")
    return b"".join(lines) + b"\n"


def file_patch(path, before, after, context, binary):
    if before == after:
        return b""
    a, b = b"a/" + path.encode(), b"b/" + path.encode()
    lines = [b"diff --git " + a + b" " + b + b"\n"]
    if before is None:
        a = b"/dev/null"
        lines.append(b"new file mode 100644\n")
    if after is None:
        b = b"/dev/null"
        lines.append(b"deleted file mode 100644\n")
    old, new = ["0" * 40 if data is None else oid("blob", data) for data in (before, after)]
    before, after = before or b"", after or b""
    is_binary = b"\0" in before or b"\0" in after
    size = 40 if is_binary and binary else 7
    mode = " 100644" if len(lines) == 1 else ""
    lines.append(f"index {old[:size]}..{new[:size]}{mode}\n".encode())
    if is_binary:
        lines.append(b"GIT binary patch\n" + _literal(after) + _literal(before) if binary
                     else b"Binary files " + a + b" and " + b + b" differ\n")
    else:
        for line in difflib.diff_bytes(difflib.unified_diff, before.splitlines(True), after.splitlines(True),
                                       fromfile=a, tofile=b, n=context):
            lines.append(line if line.endswith(b"\n") else line + b"\n\\ No newline at end of file\n")
    return b"".join(lines)
