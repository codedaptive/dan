# leftover_promotion: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def leftover_promotion(path: Path, record: dict, *, requested: str | None = None,
                       refusal: PromotionRefused | None = None) -> PromotionRefused:
    """The refusal for a promote.json left behind: either a promote asked for a different commit (requested), or
    finish_promotion refused the record, leaving it in place (refusal). Names the file, its C and old_integration,
    and the way out."""
    held = (f"{path} holds an unfinished promotion of {record.get('C')} "
            f"(old_integration {record.get('old_integration')})")
    if refusal is None:
        return PromotionRefused(f"{held}; promote {requested} names a different commit. Run "
                                f"`codeteam-land <manifest> promote` with no hash, which finishes the leftover or "
                                f"names what stops it, or clear {path}")
    return PromotionRefused(f"{held} that cannot finish: {_refusing_step(refusal)} refused: {refusal}. "
                            f"Finish that cause and promote again, or clear {path}")


def _refusing_step(refusal: PromotionRefused) -> str:
    # The step is the top-level function finish_promotion called on the way to the refusal. When finish_promotion
    # raised itself, or its direct callee is a nested helper (ancestry's closure is_ancestor), the step is
    # finish_promotion.
    tb = refusal.__traceback__
    while tb is not None and tb.tb_frame.f_code.co_name != "finish_promotion":
        tb = tb.tb_next
    if tb is None or tb.tb_next is None or "<locals>" in tb.tb_next.tb_frame.f_code.co_qualname:
        return "finish_promotion"
    return tb.tb_next.tb_frame.f_code.co_name
