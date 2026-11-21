# moves_label: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def moves_label(moves: list[dict]) -> str:
    """A test-move landing's label (D576): where its moved tests next run."""
    if any(move["group"] == "integration" for move in moves):
        return "test-move: no build; the moved tests run in the integration step"
    return "test-move: no build; the moved tests run at Stage 6"
