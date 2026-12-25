from dan.hooks.words.tokens import tokens


def tilde_quotes(cmd: str, words: list[str], literal: bool = False) -> dict[str, bool]:
    if "~" not in cmd:
        return {}
    try:
        neutral = tokens(cmd, neutral=True)
    except ValueError:
        return {}
    if len(words) != len(neutral):
        return {}
    quotes = {}
    for word, plain in zip(words, neutral):
        if word.startswith("~"):
            quotes[word] = literal or plain != word or quotes.get(word, False)
    return quotes
