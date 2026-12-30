from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, Self

from dan.model.policy_fault import PolicyFault

_FIELDS = {"join": ("revision", "set"), "zone-test-pass": ("revision", "outcome"),
           "push-verified": ("pushed", "remote")}
_STEPS = {kind.replace("-", "_"): kind for kind in _FIELDS}


def _malformed(index: int, kind: str, entry: object) -> PolicyFault:
    ident = f" id={entry['id']}" if isinstance(entry, Mapping) and "id" in entry else ""
    return PolicyFault("malformed", f"history[{index}] kind={kind}{ident}")


@dataclass(frozen=True, init=False, eq=False, repr=False)
class LifecycleFact:
    def __init__(self, *, kind: Literal["join", "zone-test-pass", "push-verified"], **values: str | None) -> None:
        required, optional = _FIELDS[kind]
        if required not in values or values.keys() - {required, optional}:
            raise TypeError(f"invalid {kind} fields: {sorted(values)}")
        vars(self).update({"kind": kind, required: values[required], optional: values.get(optional)})

    def __eq__(self, other: object) -> bool:
        return vars(self) == vars(other) if isinstance(other, LifecycleFact) else NotImplemented

    def __hash__(self) -> int:
        return hash(tuple(vars(self).items()))

    def __repr__(self) -> str:
        return f"LifecycleFact({', '.join(f'{name}={value!r}' for name, value in vars(self).items())})"

    @classmethod
    def from_history(cls, record: Mapping | None) -> tuple[Self, ...]:
        if record is None:
            raise PolicyFault("absent")
        history = record.get("history")
        if not isinstance(history, list):
            raise PolicyFault("malformed", "history is not a list")
        return tuple(fact for index, entry in enumerate(history) if (fact := cls._from_entry(index, entry)))

    @classmethod
    def _from_entry(cls, index: int, entry: object) -> Self | None:
        match entry:
            case {"event": str()}:
                return None
            case {"event": {"step": {**step}}} if len(step) == 1:
                [(name, payload)] = step.items()
            case {"event": {**event}} if "step" not in event:
                return None
            case _:
                raise _malformed(index, "unknown", entry)
        if (kind := _STEPS.get(name)) is None:
            return None
        required, optional = _FIELDS[kind]
        match payload:
            case {**fields} if (isinstance(fields.get(required), str)
                               and isinstance(fields.get(optional), str | None)):
                return cls(kind=kind, **{required: fields[required], optional: fields.get(optional)})
        raise _malformed(index, kind, entry)
