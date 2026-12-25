import sys

from dan.model.errors import InstallFailed


def install_service(install, ports) -> int:
    try:
        print(install(ports))
    except InstallFailed as error:
        print(error, file=sys.stderr)
        return 1
    return 0
