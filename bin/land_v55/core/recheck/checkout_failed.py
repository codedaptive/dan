# checkout_failed: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

class CheckoutFailed(Exception):
    def __init__(self, M: str, error: str) -> None:
        super().__init__(error)
        self.M = M
        self.error = error
