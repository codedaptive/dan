"""The herdr app, driven through its command line."""
import json

from dan.model.errors import ProcessError
from dan.model.herdr_app_error import HerdrAppError
from dan.model.herdr_app_unknown import HerdrAppUnknown
from dan.model.process import Result
from dan.ports.proc import Proc

TIMEOUT_SECONDS = 15.0


class HerdrAppCommand:
    def __init__(self, proc: Proc, binary: str = "herdr-app"):
        self.proc = proc
        self.binary = binary

    def available(self) -> bool:
        try:
            return self._run("commands").returncode == 0
        except ProcessError:
            return False

    def name_space(self, space_id: str, name: str) -> None:
        self._rename("space.rename", space_id, name)

    def name_tab(self, space_id: str, tab_id: str, name: str) -> None:
        self._rename("tab.rename", tab_id, name)

    def _run(self, *args: str) -> Result:
        return self.proc.run([self.binary, *args], timeout=TIMEOUT_SECONDS, capture="both", stdin=b"")

    def _rename(self, operation: str, item_id: str, name: str) -> None:
        try:
            result = self._run("do", operation, json.dumps({"id": item_id, "name": name}))
        except ProcessError as error:
            raise HerdrAppError(str(error)) from error
        if result.returncode:
            failure = self._failure(result)
            unknown = f"no {operation.partition('.')[0]} {json.dumps(item_id)}"
            raise (HerdrAppUnknown if failure == unknown else HerdrAppError)(failure)

    def _failure(self, result: Result) -> str:
        try:
            answer = json.loads(result.text())
        except ValueError:
            answer = None
        if isinstance(answer, dict) and isinstance(answer.get("error"), str):
            return answer["error"]
        return result.error_text().strip() or f"{self.binary} exited {result.returncode}"
