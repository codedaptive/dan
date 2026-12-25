"""PromptTransport: types the message into the session's input through herdr (`agent prompt`)."""
from dan.model.errors import HerdrError
from dan.model.errors import Refused


class PromptTransport:
    name = "herdr-prompt"

    def __init__(self, herdr):
        self.herdr = herdr

    def deliver(self, agent_name, text):
        try:
            self.herdr.agent_prompt(agent_name, text)
        except HerdrError as e:
            raise Refused(e.code)
        return True
