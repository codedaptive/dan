"""The commit-files and revision-message interfaces under both history backends."""

import json

import pytest

import codeteam_jj as layer


@pytest.mark.parametrize("scenario", ["committed", "refused", "jj"], ids=str)
def test_commit_files(ccwuji_case, scenario):
    repo, config, calls, answers, run = ccwuji_case
    command = ("commit-files", "a/file", "a/other", "--message=-review a", "--json", "--actor", "codeteam-land")
    answer = {"verb": "commit-files", "ok": scenario == "committed", "outcome": "committed",
              "exit": 0, "lines": [], "commit": "0123456789abcdef0123456789abcdef01234567"}
    if scenario == "refused":
        answer.update(outcome="refused", exit=3, lines=["not at zone tip"])
    answers[command] = (answer["exit"], json.dumps(answer))
    if scenario == "jj":
        (repo / "team.toml").write_text('[land]\nhistory = "jj"\n')
    if scenario == "committed":
        assert layer.commit_files(repo, ["a/file", "a/other"], "-review a", config=config, run=run) == \
            "0123456789abcdef0123456789abcdef01234567"
    else:
        with pytest.raises(layer.JjError) as error:
            layer.commit_files(repo, ["a/file", "a/other"], "-review a", config=config, run=run)
        if scenario == "refused":
            assert error.value.answer == answer
    assert calls == ([] if scenario == "jj" else [([layer.CCWUJI, *command], repo)])


@pytest.mark.parametrize("history", ["ccwuji", "jj"])
def test_description(ccwuji_case, history):
    repo, config, calls, answers, run = ccwuji_case
    (repo / "team.toml").write_text(f'[land]\nhistory = "{history}"\n')
    if history == "ccwuji":
        command = ("log", "-1", "--format=%B", "rev123")
        expected_call = ([layer.GIT, *command], repo)
    else:
        command = ("log", "-r", "rev123", "--no-graph", "-T", "description")
        expected_call = ([layer.JJ, *layer.NO_EDITOR, *command], repo)
        answers[(*layer.NO_EDITOR, "--version")] = (0, "jj 0.47.1\n")
        command = (*layer.NO_EDITOR, *command)
    answers[command] = (0, "subject\n\nbody\n\n")
    assert layer.description(repo, "rev123", config=config, run=run) == "subject\n\nbody\n\n"
    assert calls[-1] == expected_call


@pytest.mark.parametrize("history", ["ccwuji", "jj"])
def test_messages(ccwuji_case, history):
    repo, config, calls, answers, run = ccwuji_case
    (repo / "team.toml").write_text(f'[land]\nhistory = "{history}"\n')
    if history == "ccwuji":
        command = ("log", "--format=%B", "base123..tip456")
        expected_call = ([layer.GIT, *command], repo)
    else:
        command = ("log", "-r", "base123..tip456", "--no-graph", "-T", "description")
        expected_call = ([layer.JJ, *layer.NO_EDITOR, *command], repo)
        answers[(*layer.NO_EDITOR, "--version")] = (0, "jj 0.47.1\n")
        command = (*layer.NO_EDITOR, *command)
    answers[command] = (0, "newest\n\nolder\n\n")
    assert layer.messages(repo, "base123", "tip456", config=config, run=run) == "newest\n\nolder\n\n"
    assert calls[-1] == expected_call
