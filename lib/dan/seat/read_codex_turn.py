from dan.model.files import FilePath
from dan.ports.files import Files
from dan.seat.read_codex_rollout import read_codex_rollout
from dan.transcripts.codex_turn import CodexTurn


def read_codex_turn(files: Files, path: FilePath, tail: int = 400_000) -> CodexTurn | None:
    try:
        data = files.read_bytes(path, offset=max(0, files.info(path).size - tail))
    except OSError:
        return None
    return read_codex_rollout(data)
