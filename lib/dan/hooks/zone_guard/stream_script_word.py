def stream_script_word(word: str) -> bool:
    return word in ("-", "/dev/stdin") or word.startswith(("/dev/fd/", "/proc/self/fd/"))
