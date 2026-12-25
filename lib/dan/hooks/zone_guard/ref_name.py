def ref_name(word: str) -> str:
    """The lowercased ref the refspec or ref `word` writes: its part after the last `:`, without a leading `+`."""
    return word.removeprefix("+").rpartition(":")[2].lower()
