_EFFORT = r"(?:low|medium|high|xhigh)"
_CONTEXT = r"(?:\[1m\])?"

MODEL_FAMILIES = {
    "gpt": {
        "harnesses": ("claude", "codex"),
        "pattern": rf"gpt-(?:6\.3-astra|6\.1-(?:sol|terra))(?:\({_EFFORT}\))?" + _CONTEXT,
    },
    "agy": {
        "harnesses": ("agy",),
        "pattern": r"(?:gemini-4-neon|gemini-helium)-" + _EFFORT,
    },
    "claude": {
        "harnesses": ("claude",),
        "pattern": r"(?:claude-[a-z0-9.-]+|opus|sonnet|haiku|fable)" + _CONTEXT,
    },
    "grok": {"harnesses": ("grok",), "pattern": None},
}
