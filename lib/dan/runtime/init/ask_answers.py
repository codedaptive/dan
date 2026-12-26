from dan.model.without_credentials import without_credentials
from dan.ports.session import Session


def _mirror_value(remote: str | None) -> str:
    return "" if remote in (None, "origin") else remote


def ask_answers(session: Session, missing: list[str], record: dict) -> tuple[dict, dict]:
    remote = _mirror_value(record.get("mirror_remote"))
    defaults = {
        "candidate": record["branches"]["candidate"],
        "main": record["branches"]["main"],
        "mirror_remote": remote,
    }
    prompts = {
        "candidate": f"  candidate [{defaults['candidate']}]: ",
        "main": f"  main [{defaults['main']}]: ",
        "mirror_remote": f"  mirror_remote [{without_credentials(remote or 'private mirror')}] (none or - for off): ",
    }
    branches = {}
    top = {}
    stdout = session.ports.stdout()
    for key in missing:
        stdout.write(prompts[key])
        stdout.flush()
        answer = session.ports.read_line().strip() or defaults[key]
        if key != "mirror_remote":
            branches[key] = answer
        elif _mirror_value(answer):
            top[key] = "none" if answer == "-" else answer
    return branches, top
