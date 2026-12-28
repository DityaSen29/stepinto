"""List the calls a function makes and where each one goes."""

import ast
from collections.abc import Iterator
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from stepinto.pathfinder.module_index import ModuleIndex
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


class PathFinder:
    """Follow calls through a repo by reading its code, never running it."""

    def __init__(self, root: Path) -> None:
        self._index = ModuleIndex(root)
        self._resolver = Resolver(self._index)

    @property
    def unreadable_files(self) -> list[Path]:
        return list(self._index.unreadable)

    def functions(self) -> list[Location]:
        """List every function and method in the repo."""
        return [_location(scope) for scope in self._index.functions]

    def calls_from(self, function: Location) -> list[Call]:
        """List a function's calls in the order Python makes them."""
        for scope in self._index.functions:
            if _location(scope) == function:
                return [self._describe(call, scope) for call in _calls_in(scope.node)]
        raise ValueError(f"No function called {function.name} at {function.path}")

    def _describe(self, call: ast.Call, scope: Scope) -> Call:
        # The end of the function's name is the line a reader would point to.
        line = call.func.end_lineno or call.lineno
        text = ast.unparse(call.func)
        match self._resolver.call_target(call.func, scope):
            case Function(scope=target):
                return Call(text, line, Certainty.CERTAIN, _location(target))
            case Class(scope=target):
                constructor = self._resolver.constructor(target)
                return Call(text, line, Certainty.CERTAIN, _location(constructor))
            case Library():
                return Call(text, line, Certainty.LIBRARY)
            case _:
                return Call(text, line, Certainty.UNKNOWN)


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
