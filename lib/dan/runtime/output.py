from __future__ import annotations

from .resources import Resources


class Output(Resources):
    def say_line(self, msg):
        print(f"  {msg}", file=self.ports.stdout())

    def warn(self, msg):
        print(f"  WARN: {msg}", file=self.ports.stdout())
