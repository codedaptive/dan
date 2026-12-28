def partner_row_word(row: dict) -> str:
    if request := row.get("request"):
        return f"{row['zone']}/{request.removeprefix('rwt-')}"
    return row["zone"]
