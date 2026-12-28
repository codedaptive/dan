from dan.hooks.session import Session
from dan.model.new_stored_names import NEW_STORED


def send_note(ctx: Session, target: str, text: str) -> None:
    ctx.ports.proc.spawn_detached([
        str(ctx.CT_HOME / "v2" / "bin" / "codeteam2"), "say", str(ctx.manifest), "general", NEW_STORED.sender,
        "NOTE", target, text])
