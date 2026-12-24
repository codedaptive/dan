from dan.model.errors import JjError
from dan.model.installed_plugins import installed_plugins
from dan.model.team import Team


class MemoryBackend:
    _BACKENDS = ("moot", "files")

    @staticmethod
    def word(text: str | None) -> str | None:
        word = text.strip() if text is not None else None
        return word if word in MemoryBackend._BACKENDS else None

    @staticmethod
    def key(team: Team, path: str) -> str | None:
        memory = team.get("memory", {})
        if not isinstance(memory, dict):
            raise JjError(f"[memory] = {memory!r} in {path}: codeteam needs a table")
        if "backend" not in memory:
            return None
        value = memory["backend"]
        if value not in MemoryBackend._BACKENDS:
            raise JjError(f'[memory] backend = {value!r} in {path}: codeteam knows only "moot" and "files"')
        return value

    @staticmethod
    def plugin_present(text: str | None) -> bool:
        return any(name.partition("@")[0] == "mootx01" for name in installed_plugins(text) or {})

    @staticmethod
    def choose(key: str | None, word: str | None, present: bool) -> str:
        if key is not None:
            return key
        if word is not None:
            return word
        return "moot" if present else "files"
