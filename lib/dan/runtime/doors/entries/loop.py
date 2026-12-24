from pathlib import Path


def loop(root: Path, argv: list[str]) -> int | None:
    if argv[:1] == ["plugin"]:
        from codeteam2.plugin_main import main  # noqa: E402
        return main(argv[1:])
    from codeteam2.cli import main  # noqa: E402
    main(argv)
