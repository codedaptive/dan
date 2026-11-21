"""The launchd label of a herdr session's server job."""


def launchd_label(session: str) -> str:
    # Escaping underscores as well as other bytes keeps distinct session names distinct.
    return "com.bob.codeteam2.herdr." + "".join(
        chr(byte) if byte in b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.-"
        else f"_{byte:02x}" for byte in session.encode("utf-8")
    )
