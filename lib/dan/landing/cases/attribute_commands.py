from types import SimpleNamespace


def attribute_commands(setup: SimpleNamespace, monkeypatch) -> None:
    original = setup.command

    def command(*args):
        if args[0] not in ("join", "zit"):
            return original(*args)
        with monkeypatch.context() as context:
            context.setenv("CODETEAM_SESSION", "join-performer" if args[0] == "join" else "test-performer")
            context.setattr(setup.ports.clock, "now", lambda: 1735689600.0 if args[0] == "join" else 1735776000.0)
            return original(*args)

    setup.command = command
