"""The text of a transcript's user record, as cache_read_count's segments and recognisers read it."""
import re

# A loop delivery, plain or pasted into the prompt box (herdr types long prompts as pasted content).
_PROMPT = re.compile(r"\s*(?:<pasted_content[^>]*>\s*)?(\[codeteam\].*)", re.S)


def prompt_text(record: dict) -> str:
    """The record's text blocks: from `[codeteam]` on for a loop delivery, else stripped. Tool results are not
    text blocks, so they read as empty."""
    content = record.get("message", {}).get("content")
    if isinstance(content, list):
        content = "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    text = content if isinstance(content, str) else ""
    prompt = _PROMPT.match(text)
    return prompt.group(1) if prompt else text.strip()
