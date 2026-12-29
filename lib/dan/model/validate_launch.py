import json

from .codex_overrides import CODEX_OVERRIDES
from .model_refused import ModelRefused
from .route import route
from .validate_settings import validate_settings


def _inline_settings(value, routing):
    if value is None or not value.lstrip().startswith("{"):
        raise ModelRefused("resolve settings files before dispatch", model=None, source="--settings")
    try:
        settings = json.loads(value)
    except ValueError as e:
        raise ModelRefused(str(e), model=None, source="--settings") from None
    try:
        validate_settings(settings, routing=routing)
    except ModelRefused as e:
        raise ModelRefused(str(e), model=e.model, source=f"--settings ({e.source})") from None


def _check_other_flag(harness, flag):
    if flag in ("--agents", "--model-override", "--model-provider", "--fallback", "--review-model"):
        raise ModelRefused("unresolved override", model=None, source=flag)
    if harness == "codex" and flag in (*CODEX_OVERRIDES, "--profile", "-p"):
        raise ModelRefused("resolve Codex configuration before dispatch", model=None, source=flag)
    if flag.startswith(("-m", "-c", "-p")):
        raise ModelRefused("ambiguous launch flag", model=None, source=flag)


def _options(harness, argv, snapshot):
    words = iter(argv)
    for word in words:
        if word == "--":
            break
        flag, equals, value = word.partition("=")
        if flag in ("--model", "-m", "--fallback-model") or (harness == "claude" and flag == "--settings"):
            yield flag, value if equals else next(words, None)
        elif word == "-p" and snapshot and next(words, None) == snapshot:
            snapshot = None
        else:
            _check_other_flag(harness, flag)


def validate_launch(harness: str, argv: list[str] | tuple[str, ...], env: dict, *,
                    role: str | None = None, parent: str | None = None, routing: dict | None = None,
                    snapshot: str | None = None) -> None:
    def check_flag(flag, model, fallback=None):
        try:
            route(harness, model, fallback=fallback, role=role, parent=parent, routing=routing)
        except ModelRefused as e:
            raise e.with_source(flag) from None

    if harness not in ("claude", "codex"):
        raise ValueError("use the dedicated agy launcher")
    selected, fallback, inline = _launch_models(_options(harness, argv, snapshot if harness == "codex" else None), check_flag)
    if selected is not None and fallback is not None and routing and "fallback_families" in routing:
        check_flag("--fallback-model", selected, fallback=fallback)
    validate_settings(env, routing=routing)
    for value in inline:
        _inline_settings(value, routing)
    if selected is None:
        raise ModelRefused("one explicit model required", model=None, source="--model")


def _launch_models(options, check_flag):
    selected = None
    fallback = None
    inline = []
    for flag, value in options:
        if flag == "--settings":
            inline.append(value)
            continue
        if isinstance(value, str) and value.strip() == "":
            value = None
        if flag != "--fallback-model" and selected is not None:
            raise ModelRefused("missing model" if value is None else "one explicit model required",
                               model=None, source=f"{flag} (second)")
        check_flag(flag, value)
        if flag != "--fallback-model":
            selected = value
        elif fallback is not None:
            raise ModelRefused("at most one fallback model allowed", model=None, source=flag)
        else:
            fallback = value
    return selected, fallback, inline
