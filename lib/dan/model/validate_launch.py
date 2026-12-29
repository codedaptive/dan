import json
from functools import partial

from .codex_overrides import CODEX_OVERRIDES
from .model_refused import ModelRefused
from .route import route
from .validate_settings import validate_settings


def _inline_settings(value, check):
    if value is None or not value.lstrip().startswith("{"):
        raise ModelRefused("resolve settings files before dispatch", model=None, source="--settings")
    try:
        settings = json.loads(value)
    except ValueError as e:
        raise ModelRefused(str(e), model=None, source="--settings") from None
    try:
        check(settings)
    except ModelRefused as e:
        raise ModelRefused(str(e), model=e.model, source=f"--settings ({e.source})") from None


def _check_other_flag(harness, word, parent):
    if word == "-p" and (parent, harness) == ("codex", "claude"):
        return
    flag = word.partition("=")[0]
    if flag in ("--agents", "--model-override", "--model-provider", "--fallback", "--review-model"):
        raise ModelRefused("unresolved override", model=None, source=flag)
    if harness == "codex" and flag in (*CODEX_OVERRIDES, "--profile", "-p"):
        raise ModelRefused("resolve Codex configuration before dispatch", model=None, source=flag)
    if flag.startswith(("-m", "-c", "-p")):
        raise ModelRefused("ambiguous launch flag", model=None, source=flag)


def _check_bypass(harness, argv):
    if harness not in ("agy", "grok"):
        return
    previous = None
    for word in argv:
        if word == "--":
            return
        flag, _, value = word.partition("=")
        mode = value if flag == "--permission-mode" else word if previous == "--permission-mode" else None
        if flag in ("--dangerously-skip-permissions", "--always-approve"):
            raise ModelRefused("bypass flag refused", model=None, source=flag)
        if mode == "bypassPermissions":
            raise ModelRefused("bypass flag refused", model=None, source="--permission-mode")
        previous = word


def _check_print(harness, argv, parent):
    end = argv.index("--") if "--" in argv else len(argv)
    if (parent, harness) == ("codex", "claude") and not {"-p", "--print"} & set(argv[:end]):
        raise ModelRefused("a Claude child of a Codex seat runs as claude -p", model=None, source="-p")


def _options(harness, argv, snapshot, parent):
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
            _check_other_flag(harness, word, parent)


def validate_launch(harness: str, argv: list[str] | tuple[str, ...], env: dict, *,
                    role: str | None = None, parent: str | None = None, routing: dict | None = None,
                    snapshot: str | None = None, grok_models: list[str] | tuple[str, ...] = ()) -> None:
    def check_flag(flag, model, fallback=None):
        try:
            route(harness, model, fallback=fallback, role=role, parent=parent, routing=routing,
                  grok_models=grok_models)
        except ModelRefused as e:
            raise e.with_source(flag) from None

    if harness not in ("claude", "codex", "agy", "grok"):
        raise ValueError("unrecognized harness")
    _check_bypass(harness, argv)
    options = _options(harness, argv, snapshot if harness == "codex" else None, parent)
    selected, fallback, inline = _launch_models(options, check_flag)
    if None not in (selected, fallback) and (harness == "agy" or "fallback_families" in (routing or {})):
        check_flag("--fallback-model", selected, fallback=fallback)
    check_settings = partial(validate_settings, harness=harness, parent=parent, routing=routing,
                             grok_models=grok_models)
    check_settings(env)
    for value in inline:
        _inline_settings(value, check_settings)
    if selected is None:
        raise ModelRefused("one explicit model required", model=None, source="--model")
    _check_print(harness, argv, parent)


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
