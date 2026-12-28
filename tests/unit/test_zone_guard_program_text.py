# codechi:test zut
import pytest

from dan.hooks.zone_guard.program_text import program_text


@pytest.mark.parametrize("cmd,words,expected", [
    pytest.param("python", ["python", "-c", "print(1)"], (2, "print(1)"), id="python-c"),
    pytest.param("python", ["python", "-cprint(1)"], (1, "print(1)"), id="python-glued-c"),
    pytest.param("python3.12", ["python3.12", "-c", "print(1)"], (2, "print(1)"), id="python-versioned"),
    pytest.param("python", ["python", "-Bu", "-c", "X"], (3, "X"), id="python-option-cluster"),
    pytest.param("python", ["python", "-BucX"], (1, "X"), id="python-glued-cluster"),
    pytest.param("python", ["python", "-W", "ignore", "-X", "dev", "-c", "X"], (6, "X"), id="python-valued-options"),
    pytest.param("python", ["python", "script.py", "-c", "X"], None, id="python-script"),
    pytest.param("python", ["python", "-", "-c", "X"], None, id="python-stdin"),
    pytest.param("node", ["node", "-e", "X"], (2, "X"), id="node-e"),
    pytest.param("node", ["node", "-p", "X"], (2, "X"), id="node-p"),
    pytest.param("node", ["node", "--eval", "X"], (2, "X"), id="node-eval"),
    pytest.param("node", ["node", "--eval=X"], (1, "X"), id="node-glued-eval"),
    pytest.param("node", ["node", "-pe", "X"], (2, "X"), id="node-pe"),
    pytest.param("perl", ["perl", "-e", "X"], (2, "X"), id="perl-e"),
    pytest.param("perl", ["perl", "-eX"], (1, "X"), id="perl-glued-e"),
    pytest.param("perl", ["perl", "-lane", "X"], (2, "X"), id="perl-lane"),
    pytest.param("perl", ["perl", "-I", "lib", "-e", "X"], (4, "X"), id="perl-valued-I"),
    pytest.param("ruby", ["ruby", "-e", "puts 1"], (2, "puts 1"), id="ruby-e"),
    pytest.param("ruby", ["ruby", "-eputs"], (1, "puts"), id="ruby-glued-e"),
    pytest.param("ruby", ["ruby", "-n", "-e", "X"], (3, "X"), id="ruby-n"),
    pytest.param("ruby", ["ruby", "-I", "lib", "-e", "X"], (4, "X"), id="ruby-valued-I"),
    pytest.param("ruby", ["ruby", "-v", "-e", "X"], (3, "X"), id="ruby-v"),
    pytest.param("ruby", ["ruby", "-W0", "-e", "X"], (3, "X"), id="ruby-W0"),
    pytest.param("ruby", ["ruby", "-d", "-e", "X"], (3, "X"), id="ruby-d"),
    pytest.param("ruby", ["ruby", "-s", "-e", "X"], (3, "X"), id="ruby-s"),
    pytest.param("ruby", ["ruby", "-c", "-e", "X"], (3, "X"), id="ruby-c"),
    pytest.param("ruby", ["ruby", "-E", "UTF-8", "-e", "X"], (4, "X"), id="ruby-valued-E"),
    pytest.param("ruby", ["ruby", "--disable-gems", "-e", "X"], (3, "X"), id="ruby-disable-gems"),
    pytest.param("ruby", ["ruby", "-0", "-e", "X"], (3, "X"), id="ruby-0"),
    pytest.param("ruby", ["ruby", "script.rb"], None, id="ruby-script"),
])
def test_program_text(cmd, words, expected):
    assert program_text(cmd, words) == expected
