# codechi:test zit
import os
import shlex

import pytest


@pytest.mark.parametrize("command,allowed", [
    pytest.param("rm {link}", True, id="rm-link"),
    pytest.param("unlink {link}", True, id="unlink-link"),
    pytest.param("rm -f {link}", True, id="rm-force-link"),
    pytest.param("rm {other_link}", False, id="rm-link-outside-parent"),
    pytest.param("rm {relative_link}", False, id="rm-link-relative-escape"),
    pytest.param("rm {dir_link}/../link", False, id="rm-link-dotdot-after-link"),
    pytest.param("rm {dir_link}/../victim", False, id="rm-file-dotdot-after-link"),
    pytest.param("rm {dir_link}/", False, id="rm-link-trailing-slash"),
    pytest.param("rm -r {dir_link}", False, id="rm-recursive-lower"),
    pytest.param("rm -rf {dir_link}", False, id="rm-recursive-force"),
    pytest.param("rm -R {dir_link}", False, id="rm-recursive-upper"),
    pytest.param("rm --recursive {dir_link}", False, id="rm-recursive-long"),
    pytest.param("rm -fr {dir_link}", False, id="rm-force-recursive"),
    pytest.param("rm {dir_link} -r", False, id="rm-recursive-after-operand"),
    pytest.param("echo x > {link}", False, id="redirect-through-link"),
    pytest.param("echo x | tee {link}", False, id="tee-through-link"),
    pytest.param("cp source.txt {link}", False, id="copy-through-link"),
    pytest.param("rm {dir_link}/.", False, id="rm-link-final-dot"),
    pytest.param("rm {allow_link}", False, id="rm-link-to-allow-file"),
    pytest.param("unlink {allow_link}", False, id="unlink-link-to-allow-file"),
])
def test_decide_remove_link(guard, command, allowed):
    guard.allow_file.write_text('[AKit]\nwrite = []\n')
    (guard.a / "source.txt").write_text("x")
    (guard.b / "f").write_text("x")
    (guard.a / "link").symlink_to(guard.b / "f")
    (guard.a / "dir-link").symlink_to(guard.b, target_is_directory=True)
    (guard.b / "link").symlink_to(guard.a / "source.txt")
    (guard.b.parent / "victim").write_text("x")
    (guard.a / "allow-link").symlink_to(guard.allow_file)
    command = command.format(
        link=shlex.quote(str(guard.a / "link")),
        dir_link=shlex.quote(str(guard.a / "dir-link")),
        other_link=shlex.quote(str(guard.b / "link")),
        relative_link=shlex.quote(os.path.relpath(guard.b / "link", guard.a)),
        allow_link=shlex.quote(str(guard.a / "allow-link")),
    )
    result = guard.decide("Bash", {"command": command}, str(guard.a))
    if allowed:
        assert result is None
    else:
        assert isinstance(result, str)
