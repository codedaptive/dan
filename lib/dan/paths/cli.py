import os
import sys
from collections.abc import Mapping, Sequence

from .home import expand_home
from .install_root import install_root
from .team_name import team_name


def main(argv: Sequence[str], environ: Mapping[str, str]) -> int:
    match argv:
        case ["install-root"]:
            print(install_root(environ, lambda path: expand_home(path, environ.get("HOME", ""), lambda user: None)))
        case ["team-name"]:
            print(team_name(environ))
        case _:
            print("usage: python3 -m dan.paths.cli install-root|team-name", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ))
