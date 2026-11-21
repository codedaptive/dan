# leftover_promotion: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def leftover_promotion(path: Path, record: dict, *, requested: str | None = None,
                       refusal: PromotionRefused | None = None) -> PromotionRefused:
    """The refusal for a leftover promote.json: either a promote asked for a different commit (requested), or the
    leftover's own replay was refused (refusal). Names the file, its C and old_integration, and the way out."""
    held = (f"{path} holds an unfinished promotion of {record.get('C')} "
            f"(old_integration {record.get('old_integration')})")
    if refusal is None:
        return PromotionRefused(f"{held}; promote {requested} names a different commit. Run "
                                f"`codeteam-land <manifest> promote` with no hash to finish the leftover, or clear {path}")
    return PromotionRefused(f"{held} that cannot finish: {_refusing_step(refusal)} refused: {refusal}. "
                            f"Finish that cause and promote again, or clear {path}")


def _refusing_step(refusal: PromotionRefused) -> str:
    # The step is the function finish_promotion called, not the innermost frame: a helper such as
    # ancestry's closure may raise on that step's behalf.
    tb = refusal.__traceback__
    while tb is not None and tb.tb_frame.f_code.co_name != "finish_promotion":
        tb = tb.tb_next
    if tb is None or tb.tb_next is None:
        return "finish_promotion"
    return tb.tb_next.tb_frame.f_code.co_name
