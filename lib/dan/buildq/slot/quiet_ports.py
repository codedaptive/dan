import copy


def quiet_ports(ports):
    quiet = copy.copy(ports)
    quiet.report = lambda message: None
    return quiet
