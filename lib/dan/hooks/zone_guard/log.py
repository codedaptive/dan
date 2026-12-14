import time


def log(ctx, result, why=""):
    try:
        ctx.ports.files.ensure_folder(ctx.LOG.parent)
        ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ctx.ports.clock.now()))
        ctx.ports.files.append(ctx.LOG, f"{ts} | zone-guard | lane={ctx.LANE} | zone={ctx.ZONE} | result={result} | {why[:300]}\n")
    except OSError:
        pass
