from dan.hooks.zone_guard.program_text_index import program_text_index


def _closing(words, k):
    """The index of the last word of the backtick span opened in words[k] (an odd number of backticks in it): the
    next word with an odd number, which closes it; k when words[k] opens none or none closes it."""
    if words[k].count("`") % 2 == 0:
        return k
    return next((j for j in range(k + 1, len(words)) if words[j].count("`") % 2), k)


def runner_arguments(cmd: str, words: list[str]) -> list[tuple[str, list[str]]]:
    """The (argument, words after it) pairs inner_git judges. rg runs only its --pre value (`--pre X` or
    `--pre=X`); --pre-glob's value names files. Other runners keep all arguments but an interpreter's code
    argument (program_text_index), joining a backtick span the tokenizer split across words (`` `which git` ``)."""
    if cmd == "rg":
        pairs = [(words[k + 1], words[k + 2:]) for k in range(len(words) - 1) if words[k] == "--pre"]
        return pairs + [(w.removeprefix("--pre="), words[k + 1:]) for k, w in enumerate(words) if w.startswith("--pre=")]
    pairs, k, text = [], 1, program_text_index(cmd, words)
    while k < len(words):
        if k == text:
            k += 1
            continue
        end = _closing(words, k)
        pairs.append((" ".join(words[k:end + 1]), words[end + 1:]))
        k = end + 1
    return pairs
