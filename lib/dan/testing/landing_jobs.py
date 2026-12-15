"""Scoped observers for the immediate collaborators of a landing job."""
from inspect import Parameter, signature


def isolate(monkeypatch, module, *names):
    """Let each case supply recorders for named imports on its own fake bundle."""
    for name in names:
        job = getattr(module, name)
        keyword = signature(job).parameters["ports"].kind == Parameter.KEYWORD_ONLY
        monkeypatch.setattr(module, name, _observer(job, name, keyword))


def _observer(job, name, keyword):
    def observe(*args, **kwargs):
        ports = kwargs["ports"] if keyword else args[0]
        recorder = getattr(ports, name, None)
        if recorder is None:
            return job(*args, **kwargs)
        if keyword:
            del kwargs["ports"]
        else:
            args = args[1:]
        return recorder(*args, **kwargs)

    return observe
