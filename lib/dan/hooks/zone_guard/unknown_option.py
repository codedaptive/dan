from dan.hooks.zone_guard.runners import RUNNERS
from dan.hooks.zone_guard.takes_no_value import takes_no_value

_CONTAINER = frozenset("""
    --add-host --annotation --attach --blkio-weight --blkio-weight-device --cap-add --cap-drop --cgroup-parent
    --cgroupns --cidfile --config --cpu-period --cpu-quota --cpu-rt-period --cpu-rt-runtime --cpu-shares --cpus
    --cpuset-cpus --cpuset-mems --detach-keys --device --device-cgroup-rule --device-read-bps --device-read-iops
    --device-write-bps --device-write-iops --dns --dns-opt --dns-option --dns-search --entrypoint --env --env-file
    --expose --file --gpus --group-add --health-cmd --health-interval --health-retries --health-start-period
    --health-timeout --hostname --index --ip --ip6 --ipc --label --label-file --link-local-ip --log-driver --log-level
    --log-opt --mac-address --memory --memory-reservation --memory-swap --memory-swappiness --mount --name --net
    --network --network-alias --oom-score-adj --parallel --pid --pids-limit --platform --profile --project-directory
    --project-name --publish --pull --restart --runtime --security-opt --shm-size --stop-signal --stop-timeout
    --storage-opt --sysctl --tmpfs --ulimit --user --userns --uts --volume --volumes-from --workdir
""".split())
_DOCKER = _CONTAINER | frozenset("""
    --ansi --context --cpu-count --cpu-percent --domainname --health-start-interval --host --io-maxbandwidth
    --io-maxiops --isolation --kernel-memory --link --net-alias --progress --tlscacert --tlscert --tlskey
    --volume-driver
""".split())
_PODMAN = _CONTAINER | frozenset("""
    --arch --authfile --cgroup-conf --cgroup-manager --cgroups --chrootdirs --conmon --conmon-pidfile --connection
    --creds --decryption-key --env-merge --events-backend --gidmap --group-entry --health-log-destination
    --health-max-log-count --health-max-log-size --health-on-failure --health-startup-cmd --health-startup-interval
    --health-startup-retries --health-startup-success --health-startup-timeout --hosts-file --hostuser --identity
    --image-volume --imagestore --init-ctr --init-path --module --network-cmd-path --network-config-dir --os
    --passwd-entry --personality --pidfile --pod --pod-id-file --preserve-fd --preserve-fds --rdt-class --requires
    --retry --retry-delay --root --runroot --runtime-flag --sdnotify --seccomp-policy --secret --shm-size-systemd
    --ssh --storage-driver --subgidname --subuidname --systemd --timeout --tmpdir --tz --uidmap --umask --unsetenv
    --url --variant --volumepath
""".split())
_KUBECTL = frozenset("""
    --annotations --as --as-group --as-uid --cache-dir --certificate-authority --client-certificate --client-key
    --cluster --container --context --env --field-manager --filename --grace-period --image --image-pull-policy
    --kubeconfig --labels --log-flush-frequency --namespace --output --override-type --overrides --password
    --pod-running-timeout --port --profile --profile-output --request-timeout --restart --server --template --timeout
    --tls-server-name --token --user --username --v --vmodule
""".split())
_VALUED = {
    "docker": ("acefhlmpuvwH", _DOCKER),
    "podman": ("acefhlmpuvw", _PODMAN),
    "kubectl": ("cflnosv", _KUBECTL),
}


def unknown_option(cmd: str, option: str) -> bool:
    """Whether `option` of docker, podman or kubectl is one the guard cannot place: neither takes_no_value nor the
    options known to take the next word name it, so which later word is the program is unknown. A short option with
    its value attached (`-uroot`) counts as one."""
    if cmd not in _VALUED or takes_no_value(cmd, option):
        return False
    letters, longs = _VALUED[cmd]
    if option.startswith("--"):
        return option not in longs
    return option[-1] not in letters or not set(option[1:-1]) <= set(RUNNERS[cmd].flag_letters)
