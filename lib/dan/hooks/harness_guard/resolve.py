from dan.hooks.harness_guard.literal_text import literal_text
from dan.hooks.words.kernel_path import kernel_path
from dan.hooks.words.real_path import RealPath


def resolve(ctx, p, cwd):
    return RealPath(kernel_path(ctx.ports.files, literal_text(ctx.expand(str(p))), cwd or ctx.cwd))
