def quoted_tilde(ctx, word: str) -> bool:
    return word.startswith("~") and ctx.state.TILDE_QUOTES.get(word) is not False
