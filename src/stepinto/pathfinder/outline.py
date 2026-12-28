"""Describe a function without showing the code inside it."""

import ast
from dataclasses import dataclass

from stepinto.pathfinder.scopes import FunctionNode, Scope, has_decorator


@dataclass(frozen=True)
class Outline:
    """What a reader may know about a function before seeing its body."""

    label: str
    parameters: tuple[str, ...]
    purpose: str | None
    body_line: int
    end_line: int

    @property
    def signature(self) -> str:
        return f"{self.label}({', '.join(self.parameters)})"


def outline_of(scope: Scope) -> Outline:
    """Outline a function, or a class that has no `__init__` of its own."""
    node = scope.node
    assert not isinstance(node, ast.Module)
    docstring = ast.get_docstring(node)
    has_code_after_docstring = docstring is not None and len(node.body) > 1
    first = node.body[1] if has_code_after_docstring else node.body[0]
    return Outline(
        label=_label(scope),
        parameters=() if isinstance(node, ast.ClassDef) else _parameters(scope, node),
        purpose=_first_paragraph(docstring) if docstring else None,
        body_line=first.lineno,
        end_line=node.end_lineno or node.lineno,
    )


def _first_paragraph(docstring: str) -> str:
    """Join the opening lines, because a sentence can run over several."""
    paragraph = docstring.strip().partition("\n\n")[0]
    return " ".join(paragraph.split())


def _label(scope: Scope) -> str:
    """Name a function the way code would, so `__init__` becomes its class."""
    name = scope.name.rpartition("<locals>.")[2]
    return name.removesuffix(".__init__")


def _parameters(scope: Scope, node: FunctionNode) -> tuple[str, ...]:
    arguments = node.args
    names = [item.arg for item in [*arguments.posonlyargs, *arguments.args]]
    if scope.is_method and not has_decorator(node, "staticmethod"):
        names = names[1:]  # Whoever calls a method doesn't pass `self`.
    if arguments.vararg:
        names.append(f"*{arguments.vararg.arg}")
    names += [item.arg for item in arguments.kwonlyargs]
    if arguments.kwarg:
        names.append(f"**{arguments.kwarg.arg}")
    return tuple(names)
