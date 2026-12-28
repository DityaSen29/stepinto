"""Describe an action the model can ask StepInto to take."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any


class ToolError(Exception):
    """A tool couldn't help. The message is written for the model."""


@dataclass(frozen=True)
class Parameter:
    name: str
    type: type[str] | type[int]
    description: str
    is_required: bool = False


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    activity: str  # Shown to the user while it runs, such as "Reading".
    parameters: tuple[Parameter, ...]
    run: Callable[..., str]

    def call(self, arguments: Mapping[str, Any]) -> str:
        """Run the tool, or raise ToolError if it can't be done."""
        self._check(arguments)
        return self.run(**arguments)

    def _check(self, arguments: Mapping[str, Any]) -> None:
        """Models sometimes invent arguments or send the wrong type."""
        known = {parameter.name: parameter for parameter in self.parameters}
        for name, value in arguments.items():
            if name not in known:
                raise ToolError(f"{self.name} has no argument called {name}.")
            if type(value) is not known[name].type:
                raise ToolError(f"{name} must be {known[name].type.__name__}.")
        for parameter in self.parameters:
            if parameter.is_required and parameter.name not in arguments:
                raise ToolError(f"{self.name} needs {parameter.name}.")
