"""PromptTransport: types the message into the session's input through herdr (`agent prompt`)."""
from ..herdr import HerdrError
from .refused import Refused


class PromptTransport:
    name = "herdr-prompt"

    def __init__(self, herdr):
        self.herdr = herdr

    def deliver(self, agent_name, text):
        try:
            self.herdr.agent_prompt(agent_name, text)
        except HerdrError as e:
            raise Refused(e.code)
