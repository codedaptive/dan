import json

from .route import route
from .validate_settings import validate_settings


def _inline_settings(value, routing):
    if value is None or not value.lstrip().startswith("{"):
        raise ValueError("resolve settings files before dispatch")
    settings = json.loads(value)
    if not isinstance(settings, dict):
        raise ValueError("settings must be an object")
    validate_settings(settings, routing=routing)


def _check_other_flag(harness, flag):
    if flag in ("--agents", "--model-override", "--model-provider", "--fallback", "--review-model"):
        raise ValueError("unresolved override")
    if harness == "codex" and flag in ("--config", "-c", "--profile", "-p", "--oss", "--local-provider"):
        raise ValueError("resolve Codex configuration before dispatch")
    if flag.startswith(("-m", "-c", "-p")):
        raise ValueError("ambiguous launch flag")


def _options(harness, argv):
    words = iter(argv)
    for word in words:
        if word == "--":
            break
        flag, equals, value = word.partition("=")
        if flag in ("--model", "-m", "--fallback-model") or (harness == "claude" and flag == "--settings"):
            yield flag, value if equals else next(words, None)
        else:
            _check_other_flag(harness, flag)


def validate_launch(harness: str, argv: list[str] | tuple[str, ...], env: dict, *,
                    role: str | None = None, parent: str | None = None, routing: dict | None = None) -> None:
    if harness not in ("claude", "codex"):
        raise ValueError("use the dedicated agy launcher")
    validate_settings(env, routing=routing)
    selected = []
    fallback = None
    for flag, value in _options(harness, argv):
        if flag == "--settings":
            _inline_settings(value, routing)
            continue
        route(harness, value, role=role, parent=parent, routing=routing)
        if flag != "--fallback-model":
            selected.append(value)
        elif fallback is not None:
            raise ValueError("at most one fallback model allowed")
        else:
            fallback = value
    if len(selected) != 1:
        raise ValueError("one explicit model required")
    if fallback is not None and routing and "fallback_families" in routing:
        route(harness, selected[0], fallback=fallback, role=role, parent=parent, routing=routing)
