from dan.hooks.zone_guard.check_write import check_write
from dan.hooks.zone_guard.sed_perl_inplace_files import sed_perl_inplace_files


def check_sed_perl(ctx, cmd, args, cwd):
    for a in sed_perl_inplace_files(cmd, args):
        check_write(ctx, a, cwd, f"{cmd} -i on")
