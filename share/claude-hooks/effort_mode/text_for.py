def text_for(level, r):
    return (f"Effort is now {level} ({r['mode']}). This replaces any earlier mode instructions.\n{r['text']}\n"
            f"End every turn with the tag [Mode: {r['mode']}].")
