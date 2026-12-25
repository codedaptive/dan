from dan.model.is_director import is_director
from dan.ports.cli import Channels


def director_line(t: Channels) -> str:
    for name, row in t.assistants.items():
        if is_director(row):
            return (
                f"\n- Message your Director, `{name}`, at once on `{t.assistant_channel(name)}` "
                "about anything stuck, any decision for the user and anything that needs the operator; "
                "the Director forwards operator asks to creator."
            )
    return ""
