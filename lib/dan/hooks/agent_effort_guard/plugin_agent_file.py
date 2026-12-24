from pathlib import Path

from dan.hooks.session import Session
from dan.model.plugin_install_path import plugin_install_path


def _read(ctx: Session, path: Path) -> str:
    try:
        return ctx.ports.files.read_text(path)
    except ValueError as error:
        raise OSError(f"{path}: {error}") from error


def plugin_agent_file(ctx: Session, config: Path, plugin: str, agent: str) -> tuple[str, Path]:
    if "/" in agent or "\\" in agent:
        raise FileNotFoundError(f"{agent!r} is not an agent name")
    record = config / "plugins" / "installed_plugins.json"
    installed = plugin_install_path(_read(ctx, record), plugin)
    if installed is None:
        raise FileNotFoundError(f"{record} gives no install path")
    path = Path(installed) / "agents" / f"{agent}.md"
    return _read(ctx, path), path
