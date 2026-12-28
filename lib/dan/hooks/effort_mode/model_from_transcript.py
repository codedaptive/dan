import re

def model_from_transcript(ctx, path):
    for line in reversed(ctx.read_tail(path, 200_000) or []):
        if '"model"' in line and '"assistant"' in line:
            m = re.search(r'"model"\s*:\s*"([^"]+)"', line)
            if m: return m.group(1)
    return ""
