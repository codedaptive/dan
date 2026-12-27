from dan.landing.folders.partner_row_word import partner_row_word


def joined_line(wo: str, bookmark: str, rows: list[dict]) -> str:
    prefix = f"joined {wo}: {bookmark}"
    if not rows:
        return prefix
    return prefix + " with " + ", ".join(f"{partner_row_word(row)} {row['tip'][:8]}" for row in rows)
