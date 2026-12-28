"""List the calls a function makes and where each one goes."""

import ast
from collections.abc import Iterator
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from stepinto.pathfinder.conditions import find_conditions
from stepinto.pathfinder.module_index import ModuleIndex
from stepinto.pathfinder.outline import Outline, outline_of
from stepinto.pathfinder.resolver import Resolver
from stepinto.pathfinder.scopes import FunctionNode, Scope
from stepinto.pathfinder.values import Class, Function, Library


class Certainty(Enum):
    """How much we know about where a call goes."""

    CERTAIN = "certain"  # It reaches a known function in this repo.
    LIBRARY = "library"  # It leaves the repo.
    UNKNOWN = "unknown"  # Reading the code isn't enough to tell.


@dataclass(frozen=True)
class Location:
    """A function's name and where it is defined."""

    name: str
    path: Path
    line: int


@dataclass(frozen=True)
class Call:
    """One call made by a function."""

    text: str
    line: int
    certainty: Certainty
    target: Location | None = None
    condition: str | None = None  # Set when the call only happens sometimes.


class PathFinder:
    """Follow calls through a repo by reading its code, never running it."""

    def __init__(self, root: Path) -> None:
        self._index = ModuleIndex(root)
        self._resolver = Resolver(self._index)
        self._functions = {_location(scope): scope for scope in self._index.functions}
        self._classes = {_location(scope): scope for scope in self._index.classes}

    @property
    def unreadable_files(self) -> list[Path]:
        return list(self._index.unreadable)

    def functions(self) -> list[Location]:
        """List every function and method in the repo."""
        return list(self._functions)

    def has_code(self, target: Location) -> bool:
        """Tell a function from a class that has no `__init__` to step into."""
        return target in self._functions

    def outline(self, target: Location) -> Outline:
        """Describe a function, or a class reached by a call."""
        return outline_of(self._functions.get(target) or self._classes[target])

    def calls_from(self, function: Location) -> list[Call]:
        """List a function's calls in the order Python makes them."""
        scope = self._functions.get(function)
        if scope is None:
            raise ValueError(f"No function called {function.name} at {function.path}")
        conditions = find_conditions(scope.node)
        return [
            self._describe(call, scope, conditions.get(call))
            for call in _calls_in(scope.node)
        ]

    def _describe(self, call: ast.Call, scope: Scope, condition: str | None) -> Call:
        certainty, target = self._destination(call, scope)
        # The end of the function's name is the line a reader would point to.
        line = call.func.end_lineno or call.lineno
        return Call(ast.unparse(call.func), line, certainty, target, condition)

    def _destination(
        self, call: ast.Call, scope: Scope
    ) -> tuple[Certainty, Location | None]:
        match self._resolver.call_target(call.func, scope):
            case Function(scope=target):
                return Certainty.CERTAIN, _location(target)
            case Class(scope=target):
                constructor = self._resolver.constructor(target)
                return Certainty.CERTAIN, _location(constructor)
            case Library():
                return Certainty.LIBRARY, None
            case _:
                return Certainty.UNKNOWN, None


def _location(scope: Scope) -> Location:
    assert not isinstance(scope.node, ast.Module)
    return Location(scope.full_name, scope.source.path, scope.node.lineno)


def _calls_in(function: FunctionNode) -> Iterator[ast.Call]:
    for statement in function.body:
        yield from _calls_under(statement)


def _calls_under(node: ast.AST) -> Iterator[ast.Call]:
    """Yield inner calls before outer ones, because Python runs them first."""
    match node:
        case ast.Lambda():
            return
        case ast.ClassDef():
            children = [*node.decorator_list, *node.bases]
        case ast.FunctionDef() | ast.AsyncFunctionDef():
            children = [*node.decorator_list, *node.args.defaults]
        case ast.ListComp() | ast.SetComp() | ast.GeneratorExp():
            children = [*node.generators, node.elt]
        case ast.DictComp():
            children = [*node.generators, node.key, node.value]
        case _:
            children = list(ast.iter_child_nodes(node))
    for child in children:
        yield from _calls_under(child)
    if isinstance(node, ast.Call):
        yield node
