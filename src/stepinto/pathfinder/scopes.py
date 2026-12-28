"""Record what each name means in every module, class and function."""

import ast
from collections import defaultdict
from dataclasses import dataclass, field
from enum import Enum, auto

from stepinto.pathfinder.source_files import SourceFile

FunctionNode = ast.FunctionDef | ast.AsyncFunctionDef


class ScopeKind(Enum):
    MODULE = auto()
    CLASS = auto()
    FUNCTION = auto()


@dataclass(frozen=True)
class Import:
    """A name brought in by an import statement."""

    module: str
    name: str | None = None  # None means the module itself.


@dataclass(frozen=True, eq=False)
class Assigned:
    """A name given a value or a type hint."""

    scope: "Scope"
    value: ast.expr | None = None
    annotation: ast.expr | None = None


class Unclear(Enum):
    """A name set in a way we don't follow, such as a loop variable."""

    UNCLEAR = auto()


@dataclass(eq=False)
class Scope:
    """A module, class or function, and the names defined directly inside it."""

    kind: ScopeKind
    name: str
    node: ast.Module | ast.ClassDef | FunctionNode
    source: SourceFile
    parent: "Scope | None" = None
    names: dict[str, list["Binding"]] = field(default_factory=lambda: defaultdict(list))
    # Only used by classes: values stored with `self.name = value`.
    self_attributes: dict[str, list["Binding"]] = field(
        default_factory=lambda: defaultdict(list)
    )
    has_star_import: bool = False

    @property
    def full_name(self) -> str:
        """The import path plus Python's own name for nested definitions."""
        return f"{self.source.module_name}.{self.name}"

    @property
    def is_method(self) -> bool:
        return (
            self.kind is ScopeKind.FUNCTION
            and self.parent is not None
            and self.parent.kind is ScopeKind.CLASS
        )


Binding = Import | Assigned | Scope | Unclear


def read_scopes(tree: ast.Module, source: SourceFile) -> list[Scope]:
    """Return the module's scope followed by every scope nested inside it."""
    module = Scope(ScopeKind.MODULE, "", tree, source)
    reader = _ScopeReader(module)
    for statement in tree.body:
        reader.visit(statement)
    return reader.found


def decorator_name(decorator: ast.expr) -> str:
    """Return the last part of a decorator's name, such as `wraps`."""
    if isinstance(decorator, ast.Call):
        decorator = decorator.func
    if isinstance(decorator, ast.Attribute):
        return decorator.attr
    return decorator.id if isinstance(decorator, ast.Name) else ""


def has_decorator(node: FunctionNode, name: str) -> bool:
    return any(decorator_name(item) == name for item in node.decorator_list)


class _ScopeReader(ast.NodeVisitor):
    """Walk a file once, filling in the scope that is currently open."""

    def __init__(self, module: Scope) -> None:
        self.current = module
        self.found = [module]

    # Definitions

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        for expression in [*node.decorator_list, *node.bases]:
            self.visit(expression)
        self._read_nested(ScopeKind.CLASS, node)

    def visit_FunctionDef(self, node: FunctionNode) -> None:
        for expression in [*node.decorator_list, *_default_values(node)]:
            self.visit(expression)
        if not has_decorator(node, "overload"):
            self._read_nested(ScopeKind.FUNCTION, node)

    visit_AsyncFunctionDef = visit_FunctionDef  # noqa: N815

    def visit_Lambda(self, node: ast.Lambda) -> None:
        """Skip lambdas, because their names don't belong to this scope."""

    def _read_nested(self, kind: ScopeKind, node: ast.ClassDef | FunctionNode) -> None:
        outer = self.current
        scope = Scope(kind, _nested_name(outer, node.name), node, outer.source, outer)
        outer.names[node.name].append(scope)
        self.found.append(scope)
        self.current = scope
        if not isinstance(node, ast.ClassDef):
            self._add_parameters(node.args)
        for statement in node.body:
            self.visit(statement)
        self._forget_outer_names(node)
        self.current = outer

    def _add_parameters(self, arguments: ast.arguments) -> None:
        outer = self.current.parent
        assert outer is not None
        for argument in _named_parameters(arguments):
            hint = Assigned(outer, annotation=argument.annotation)
            self.current.names[argument.arg].append(hint)
        for argument in (arguments.vararg, arguments.kwarg):
            if argument:
                self.current.names[argument.arg].append(Unclear.UNCLEAR)

    def _forget_outer_names(self, node: ast.AST) -> None:
        """Drop names declared `global` or `nonlocal`, which live further out."""
        for statement in ast.walk(node):
            if isinstance(statement, ast.Global | ast.Nonlocal):
                for name in statement.names:
                    self.current.names.pop(name, None)

    # Imports

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            top_level = alias.name.partition(".")[0]
            module = alias.name if alias.asname else top_level
            self.current.names[alias.asname or top_level].append(Import(module))

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        module = self._absolute_module(node)
        for alias in node.names:
            if alias.name == "*":
                self.current.has_star_import = True
            else:
                name = alias.asname or alias.name
                self.current.names[name].append(Import(module, alias.name))

    def _absolute_module(self, node: ast.ImportFrom) -> str:
        if not node.level:
            return node.module or ""
        source = self.current.source
        parts = source.module_name.split(".")
        levels_up = node.level - 1 if source.is_package else node.level
        package = parts[: len(parts) - levels_up]
        return ".".join([*package, *([node.module] if node.module else [])])

    # Values

    def visit_Assign(self, node: ast.Assign) -> None:
        self.visit(node.value)
        for target in node.targets:
            self._assign(target, Assigned(self.current, value=node.value))

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        if node.value:
            self.visit(node.value)
        self._assign(node.target, Assigned(self.current, node.value, node.annotation))

    def _assign(self, target: ast.expr, value: Assigned) -> None:
        if isinstance(target, ast.Name):
            self.current.names[target.id].append(value)
        elif isinstance(target, ast.Attribute) and self._is_self(target.value):
            assert self.current.parent is not None
            self.current.parent.self_attributes[target.attr].append(value)
        else:
            self.visit(target)

    def _is_self(self, node: ast.expr) -> bool:
        return (
            isinstance(node, ast.Name)
            and self.current.is_method
            and node.id == first_parameter(self.current)
        )

    def visit_Name(self, node: ast.Name) -> None:
        if isinstance(node.ctx, ast.Store):
            self.current.names[node.id].append(Unclear.UNCLEAR)

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        self._add_unclear(node.name)
        self.generic_visit(node)

    def visit_MatchAs(self, node: ast.MatchAs) -> None:
        self._add_unclear(node.name)
        self.generic_visit(node)

    def visit_MatchStar(self, node: ast.MatchStar) -> None:
        self._add_unclear(node.name)

    def visit_MatchMapping(self, node: ast.MatchMapping) -> None:
        self._add_unclear(node.rest)
        self.generic_visit(node)

    def _add_unclear(self, name: str | None) -> None:
        if name:
            self.current.names[name].append(Unclear.UNCLEAR)


def first_parameter(function: Scope) -> str | None:
    """Return the first parameter's name, which is `self` in most methods."""
    assert not isinstance(function.node, ast.Module | ast.ClassDef)
    arguments = function.node.args
    positional = [*arguments.posonlyargs, *arguments.args]
    return positional[0].arg if positional else None


def _named_parameters(arguments: ast.arguments) -> list[ast.arg]:
    return [*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs]


def _default_values(node: FunctionNode) -> list[ast.expr]:
    optional = [*node.args.defaults, *node.args.kw_defaults]
    return [default for default in optional if default is not None]


def _nested_name(outer: Scope, name: str) -> str:
    if outer.kind is ScopeKind.MODULE:
        return name
    separator = ".<locals>." if outer.kind is ScopeKind.FUNCTION else "."
    return f"{outer.name}{separator}{name}"
