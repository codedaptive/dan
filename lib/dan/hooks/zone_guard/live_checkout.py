def live_checkout(ctx, folder) -> bool:
    live = ctx.ports.files.realpath(ctx.CT_HOME).casefold()
    folded = str(ctx.ports.files.realpath(folder)).casefold()
    return folded == live or folded.startswith(live + "/")
