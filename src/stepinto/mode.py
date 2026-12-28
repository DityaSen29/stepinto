"""What makes one mode different from another."""

from dataclasses import dataclass

from stepinto.tool import Tool


@dataclass(frozen=True)
class Mode:
    name: str
    instructions: str
    tools: tuple[Tool, ...]
