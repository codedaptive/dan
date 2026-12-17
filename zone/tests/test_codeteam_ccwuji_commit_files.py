# codechi:test zut
"""The commit-files and revision-message interfaces."""

import json

import pytest
from dan.model.errors import JjError


@pytest.mark.parametrize("scenario", ["committed", "refused"], ids=str)
def test_commit_files(wire, ccwuji_case, scenario):
    repo, calls, answers, run = ccwuji_case
    command = ("commit-files", "a/file", "a/other", "--message=-review a", "--json", "--actor", "codeteam-land")
    answer = {"verb": "commit-files", "ok": scenario == "committed", "outcome": "committed",
              "exit": 0, "lines": [], "commit": "0123456789abcdef0123456789abcdef01234567"}
    if scenario == "refused":
        answer.update(outcome="refused", exit=3, lines=["not at zone tip"])
    answers[command] = (answer["exit"], json.dumps(answer))
    if scenario == "committed":
        assert wire(run).commit_files(repo, ["a/file", "a/other"], "-review a") == \
            "0123456789abcdef0123456789abcdef01234567"
    else:
        with pytest.raises(JjError) as error:
            wire(run).commit_files(repo, ["a/file", "a/other"], "-review a")
        assert error.value.answer == answer
    assert calls == [([wire.binary, *command], repo)]
