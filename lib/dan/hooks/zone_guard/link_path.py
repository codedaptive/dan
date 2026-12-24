from dan.hooks.words.kernel_path import kernel_path


def link_path(ctx, p, cwd):
    return kernel_path(ctx.ports.files, ctx.expand(str(p)), cwd, keep_last=True)
