import re

def model_from_transcript(path):
    """The model of the latest assistant message (follows /model switches)."""
    try:
        with open(path, "rb") as f:
            f.seek(0, 2); f.seek(max(0, f.tell() - 200_000)); tail = f.read().decode("utf-8", "ignore")
        for line in reversed(tail.splitlines()):
            if '"model"' in line and '"assistant"' in line:
                m = re.search(r'"model"\s*:\s*"([^"]+)"', line)
                if m: return m.group(1)
    except OSError:
        pass
    return ""
