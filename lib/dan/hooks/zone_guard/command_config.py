from collections.abc import Iterator


def command_config(given: list[str]) -> Iterator[tuple[str, str, str]]:
    for k, word in enumerate(given):
        if word in ("-c", "--config-env") and k + 1 < len(given):
            yield word, given[k + 1], f"{word} {given[k + 1]}"
        elif word.startswith("--config-env="):
            yield "--config-env", word.removeprefix("--config-env="), word
        elif word.startswith("-c") and len(word) > 2:
            yield "-c", word[2:], word
