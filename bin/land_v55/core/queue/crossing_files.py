# crossing_files: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def crossing_files(paths: list[str], walls, generated: dict) -> set[str]:
    """Of paths, the generated files past walls that generated_crossing lets cross because another of paths is one of
    their inputs (SPEC v5.5 §18), less those the manifest's orchestrator_owns names."""
    return {f for f in generated_crossing(paths, walls, generated)[0] if not walls.orchestrator_owned(f)}
