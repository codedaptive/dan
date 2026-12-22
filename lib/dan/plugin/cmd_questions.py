from dan.model.question_line import QuestionLine
from dan.model.team_memory_error import TeamMemoryError

from .focused_team import focused_team


def cmd_questions(ports, _) -> None:
    mf = focused_team(ports)
    if not mf:
        ports.out("No codeteam team for this workspace.")
        ports.clock.sleep(3)
        return
    try:
        team = ports.open_team(mf)
        questions = team.memory.open_questions()
    except TeamMemoryError as error:
        ports.out(f"Open questions unavailable: {error}")
    else:
        if not questions:
            ports.out("No open questions.")
        for question in questions:
            ports.out(QuestionLine.format(question))
    ports.prompt("Enter closes.")
