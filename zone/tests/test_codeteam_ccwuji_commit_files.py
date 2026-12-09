"""The commit-files and revision-message interfaces."""

import json

import pytest

import codeteam_jj as layer


@pytest.mark.parametrize("scenario", ["committed", "refused"], ids=str)
def test_commit_files(ccwuji_case, scenario):
    repo, config, calls, answers, run = ccwuji_case
    command = ("commit-files", "a/file", "a/other", "--message=-review a", "--json", "--actor", "codeteam-land")
    answer = {"verb": "commit-files", "ok": scenario == "committed", "outcome": "committed",
              "exit": 0, "lines": [], "commit": "0123456789abcdef0123456789abcdef01234567"}
    if scenario == "refused":
        answer.update(outcome="refused", exit=3, lines=["not at zone tip"])
    answers[command] = (answer["exit"], json.dumps(answer))
    if scenario == "committed":
        assert layer.commit_files(repo, ["a/file", "a/other"], "-review a", config=config, run=run) == \
            "0123456789abcdef0123456789abcdef01234567"
    else:
        with pytest.raises(layer.JjError) as error:
            layer.commit_files(repo, ["a/file", "a/other"], "-review a", config=config, run=run)
        assert error.value.answer == answer
    assert calls == [([layer.CCWUJI, *command], repo)]


def test_description(ccwuji_case):
    repo, config, calls, answers, run = ccwuji_case
    (repo / "team.toml").write_text('[land]\nhistory = "ccwuji"\n')
    command = ("log", "-1", "--format=%B", "rev123")
    answers[command] = (0, "subject\n\nbody\n\n")
    assert layer.description(repo, "rev123", config=config, run=run) == "subject\n\nbody\n\n"
    assert calls[-1] == ([layer.GIT, *command], repo)


def test_messages(ccwuji_case):
    repo, config, calls, answers, run = ccwuji_case
    (repo / "team.toml").write_text('[land]\nhistory = "ccwuji"\n')
    command = ("log", "--format=%B", "base123..tip456")
    answers[command] = (0, "newest\n\nolder\n\n")
    assert layer.messages(repo, "base123", "tip456", config=config, run=run) == "newest\n\nolder\n\n"
    assert calls[-1] == ([layer.GIT, *command], repo)
