from dan.fakes.terminals import FakeTerminals


IDLE = "────────────────────────\n› Ask Codex to do anything\n────────────────────────\n  GPT-6.3-Astra low · /WORKSPACE/toy-repo\n  ← for agents · ? for shortcuts\n"
WORKING = "• Working (3s • esc to interrupt) · 1 background terminal running · /ps to view · /stop to close\n" + IDLE
RECONNECT = "• Reconnecting... waiting for network (9s • esc to interrupt)\n  └ Connection failed: error sending request\n" + IDLE
APPROVAL = ("  Would you like to run the following command?\n\n  Environment: local\n\n"
            "  Reason: The sandbox is read-only. Allow touch to create note.txt in this folder?\n\n"
            "  $ touch note.txt\n\n› 1. Yes, proceed (y)\n"
            "  2. Yes, and don't ask again for commands that start with `touch note.txt` (p)\n"
            "  3. No, and tell Codex what to do differently (esc)\n\n"
            "  Press enter to confirm or esc to cancel\n")
APPROVAL_NO = APPROVAL.replace("› 1. Yes", "  1. Yes").replace("  3. No", "› 3. No")
TRUST = ("  Hooks need review\n  11 hooks are new or changed.\n"
         "  Hooks can run outside the sandbox after you trust them.\n\n"
         "› 1. Review hooks\n  2. Trust all and continue\n"
         "  3. Continue without trusting (hooks won't run)\n\n  enter confirm · esc skip\n")
LOGIN = "Sign in to Codex\n› Sign in with ChatGPT\n  Sign in with API key\n"


class FakeCodexScreen:
    QUESTION = "Would you like to run the following command?"
    CURSOR = "›"

    @staticmethod
    def known(text):
        return text in (APPROVAL, APPROVAL_NO, IDLE, WORKING, RECONNECT)

    @staticmethod
    def composer_ready(text):
        return text == IDLE

    @staticmethod
    def permission_prompt(text):
        if text in (APPROVAL, APPROVAL_NO):
            return {"no": "3", "command": "touch note.txt"}
        return None

    @staticmethod
    def trust_prompt(text):
        return text == TRUST

    @staticmethod
    def plain(text):
        return text

    @staticmethod
    def exit_dialog(text):
        return False

    @staticmethod
    def agent_view(text):
        return None

    @staticmethod
    def task_list_focused(text):
        return False

    @staticmethod
    def view_key(text):
        return None

    @staticmethod
    def retry_line(text):
        return None


class CodexTerminal(FakeTerminals):
    def __init__(self, text, select_no=False):
        super().__init__()
        self.text = text
        self.select_no = select_no
        self.sent = []

    def read(self, terminal, lines=0, machine=None):
        self.get(terminal, machine)
        return self.text

    def type_text(self, terminal, text, machine=None):
        self.get(terminal, machine)
        self.sent.append(text)

    def keys(self, terminal, keys, machine=None):
        self.get(terminal, machine)
        self.sent.extend(keys)
        if keys == ["enter"]:
            super().keys(terminal, keys, machine)
        elif self.select_no and keys == ["3"]:
            self.text = APPROVAL_NO

    def send(self, terminal, text, force=False, machine=None):
        self.sent.append(text)
        return super().send(terminal, text, force, machine)
