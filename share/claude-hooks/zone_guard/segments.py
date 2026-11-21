import re

SEPARATORS = {";", "&&", "||", "|", "&", "|&", ";;", "(", ")", "{", "}", "!", ";&", "&;"}


def segments(toks):
    seg, out = [], []
    for t in toks:
        if t in SEPARATORS or re.fullmatch(r"[;&|()]+", t):
            if seg:
                out.append(seg)
            seg = []
        else:
            seg.append(t)
    if seg:
        out.append(seg)
    return out
