"""The kinds of thing an expression in the code can turn out to be."""

from dataclasses import dataclass

from stepinto.pathfinder.scopes import Scope


@dataclass(frozen=True)
class Module:
    """A module inside the repo."""

    scope: Scope


@dataclass(frozen=True)
class Function:
    """A function or method inside the repo."""

    scope: Scope


@dataclass(frozen=True)
class Class:
    """A class inside the repo, or possibly one of its subclasses."""

    scope: Scope
    may_be_subclass: bool = False


@dataclass(frozen=True)
class Instance:
    """An object made from a class inside the repo."""

    scope: Scope
    may_be_subclass: bool = False


@dataclass(frozen=True)
class Library:
    """Something from outside the repo."""

    name: str
    is_instance: bool = False


@dataclass(frozen=True)
class Unknown:
    """Something that reading the code alone can't settle."""


Value = Module | Function | Class | Instance | Library | Unknown

UNKNOWN = Unknown()
