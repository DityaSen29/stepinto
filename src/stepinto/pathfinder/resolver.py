"""Work out what an expression refers to, without running any code.

The rule throughout: when there is more than one possible answer, say UNKNOWN.
"""

import ast
import builtins
from collections.abc import Iterable

from stepinto.pathfinder.module_index import ModuleIndex
from stepinto.pathfinder.scopes import (
    Assigned,
    Binding,
    Import,
    Scope,
    ScopeKind,
    decorator_name,
    first_parameter,
    has_decorator,
)
from stepinto.pathfinder.values import (
    UNKNOWN,
    Class,
    Function,
    Instance,
    Library,
    Module,
    Unknown,
    Value,
)

# Calling something with one of these decorators still runs the code below it.
TRANSPARENT_DECORATORS = frozenset(
    {
        "abstractmethod",
        "cache",
        "classmethod",
        "contextmanager",
        "asynccontextmanager",
        "dataclass",
        "final",
        "lru_cache",
        "override",
        "runtime_checkable",
        "staticmethod",
        "total_ordering",
        "wraps",
    }
)

# These base classes add no methods that a walk would care about.
IGNORED_BASES = frozenset(
    {"abc.ABC", "builtins.object", "typing.Generic", "typing.Protocol"}
)

# Type hints that name a real container instead of "anything shaped like this".
CONCRETE_TYPING_NAMES = frozenset(
    f"typing.{name}"
    for name in ("Dict", "FrozenSet", "List", "Set", "Text", "Tuple", "Type")
)
ABSTRACT_TYPE_MODULES = ("typing.", "typing_extensions.", "collections.abc.")

LITERALS = (
    ast.Constant,
    ast.Dict,
    ast.DictComp,
    ast.JoinedStr,
    ast.List,
    ast.ListComp,
    ast.Set,
    ast.SetComp,
    ast.Tuple,
)


class Resolver:
    """Answer "what is this?" for expressions anywhere in the repo."""

    def __init__(self, index: ModuleIndex) -> None:
        self._index = index
        self._in_progress: set[int] = set()
        self._ancestors: dict[Scope, list[Scope | Value]] = {}
        for scope in index.classes:
            self._ancestors[scope] = self._find_ancestors(scope, frozenset())

    # Expressions

    def evaluate(self, node: ast.expr, scope: Scope) -> Value:
        """Return what an expression refers to when used inside `scope`."""
        match node:
            case ast.Name(id=name):
                return self._look_up(name, scope)
            case ast.Attribute(value=owner, attr=name):
                return self._member(self.evaluate(owner, scope), name)
            case ast.Call(func=ast.Name(id="super"), args=[]):
                return UNKNOWN  # Only `super().method` is handled, in call_target.
            case ast.Call(func=function):
                return self._call_result(self.call_target(function, scope))
            case ast.Await(value=ast.Call(func=function)):
                target = self.call_target(function, scope)
                return self._returned_value(target, awaited=True)
            case ast.NamedExpr(value=value):
                return self.evaluate(value, scope)
            case _ if isinstance(node, LITERALS):
                return Library("builtins", is_instance=True)
            case _:
                return UNKNOWN

    def call_target(self, function: ast.expr, scope: Scope) -> Value:
        """Return the function, class or library item that a call reaches."""
        match function:
            case ast.Attribute(
                value=ast.Call(func=ast.Name(id="super"), args=[]), attr=name
            ):
                target = self._super_member(name, scope)
            case _:
                target = self.evaluate(function, scope)
        if isinstance(target, Instance):
            return self._member(target, "__call__")
        if isinstance(target, Class) and self._may_differ(target, "__init__"):
            return UNKNOWN
        return target

    def constructor(self, scope: Scope) -> Scope:
        """Return the `__init__` a class uses, or the class if it has none."""
        for ancestor in self._ancestors[scope]:
            if not isinstance(ancestor, Scope):
                break
            for binding in ancestor.names.get("__init__", []):
                if isinstance(binding, Scope):
                    return binding
        return scope

    def _call_result(self, target: Value) -> Value:
        if isinstance(target, Class):
            return Instance(target.scope, target.may_be_subclass)
        return self._returned_value(target, awaited=False)

    def _returned_value(self, target: Value, *, awaited: bool) -> Value:
        if not isinstance(target, Function):
            return UNKNOWN
        node = target.scope.node
        is_async = isinstance(node, ast.AsyncFunctionDef)
        # A context manager returns a wrapper, not what its type hint says.
        wrapped = has_decorator(node, "contextmanager") or has_decorator(
            node, "asynccontextmanager"
        )
        if is_async != awaited or wrapped or node.returns is None:
            return UNKNOWN
        assert target.scope.parent is not None
        return self._from_type_hint(node.returns, target.scope.parent)

    # Names

    def _look_up(self, name: str, scope: Scope) -> Value:
        """Search for a name the way Python does: from the inside out."""
        current: Scope | None = scope
        while current is not None:
            is_visible = current is scope or current.kind is not ScopeKind.CLASS
            if is_visible and current.names.get(name):
                return self._from_scope(name, current)
            if current.has_star_import:
                return UNKNOWN
            current = current.parent
        if hasattr(builtins, name):
            return Library(f"builtins.{name}")
        return UNKNOWN

    def _from_scope(self, name: str, scope: Scope) -> Value:
        bindings = scope.names[name]
        if scope.is_method and name == first_parameter(scope) and len(bindings) == 1:
            return self._receiver(scope)
        return self._from_bindings(bindings)

    def _receiver(self, method: Scope) -> Value:
        """Return what `self` or `cls` means inside a method."""
        owner = method.parent
        assert owner is not None
        if has_decorator(method.node, "staticmethod"):
            return UNKNOWN
        if has_decorator(method.node, "classmethod"):
            return Class(owner, may_be_subclass=True)
        return Instance(owner, may_be_subclass=True)

    def _from_bindings(self, bindings: list[Binding]) -> Value:
        """Combine every place a name is set. They must all agree."""
        hints = [
            binding
            for binding in bindings
            if isinstance(binding, Assigned) and binding.annotation
        ]
        useful = hints or [
            binding for binding in bindings if not _is_assigned_none(binding)
        ]
        return _agree(self._from_binding(binding) for binding in useful)

    def _from_binding(self, binding: Binding) -> Value:
        if id(binding) in self._in_progress:
            return UNKNOWN
        self._in_progress.add(id(binding))
        try:
            match binding:
                case Import():
                    return self._from_import(binding)
                case Scope():
                    return _from_definition(binding)
                case Assigned(scope=scope, annotation=ast.expr() as hint):
                    return self._from_type_hint(hint, scope)
                case Assigned(scope=scope, value=ast.expr() as value):
                    return self.evaluate(value, scope)
                case _:
                    return UNKNOWN
        finally:
            self._in_progress.discard(id(binding))

    def _from_import(self, item: Import) -> Value:
        module = self._index.find(item.module)
        if module is None:
            if self._index.owns(item.module):
                return UNKNOWN
            name = f"{item.module}.{item.name}" if item.name else item.module
            return Library(name)
        if item.name is None:
            return Module(module)
        return self._module_member(module, item.name)

    # Members

    def _member(self, owner: Value, name: str) -> Value:
        match owner:
            case Module(scope=module):
                return self._module_member(module, name)
            case Class() | Instance():
                if self._may_differ(owner, name):
                    return UNKNOWN
                # A class has no recorded ancestors while they are being found.
                ancestors = self._ancestors.get(owner.scope, [UNKNOWN])
                return self._inherited(ancestors, name)
            case Library(name=library, is_instance=is_instance):
                if is_instance and self._repo_replaces(library, name):
                    return UNKNOWN
                return Library(f"{library}.{name}")
            case _:
                return UNKNOWN

    def _module_member(self, module: Scope, name: str) -> Value:
        if module.names.get(name):
            return self._from_scope(name, module)
        submodule = self._index.find(f"{module.source.module_name}.{name}")
        return Module(submodule) if submodule else UNKNOWN

    def _super_member(self, name: str, scope: Scope) -> Value:
        method: Scope | None = scope
        while method is not None and not method.is_method:
            method = method.parent
        if method is None or method.parent is None:
            return UNKNOWN
        ancestors = self._ancestors[method.parent]
        # With several parents, a subclass can change what `super()` reaches.
        if any(len(_bases(item)) > 1 for item in self._family(method.parent)):
            return UNKNOWN
        return self._inherited(ancestors[1:], name)

    def _inherited(self, ancestors: list[Scope | Value], name: str) -> Value:
        """Return the first definition of `name` going up the family tree."""
        for position, ancestor in enumerate(ancestors):
            if isinstance(ancestor, Library):
                later = ancestors[position + 1 :]
                hidden = any(_defines(item, name) for item in later)
                return UNKNOWN if hidden else Library(f"{ancestor.name}.{name}")
            if not isinstance(ancestor, Scope):
                return UNKNOWN
            if _defines(ancestor, name):
                return self._from_bindings(
                    [
                        *ancestor.names.get(name, []),
                        *ancestor.self_attributes.get(name, []),
                    ]
                )
        return UNKNOWN

    def _may_differ(self, owner: Class | Instance, name: str) -> bool:
        """Check whether a subclass in the repo has its own version."""
        return owner.may_be_subclass and any(
            _defines(scope, name)
            for scope in self._family(owner.scope)
            if scope is not owner.scope
        )

    def _family(self, scope: Scope) -> list[Scope]:
        """Return a class and every class in the repo built on it."""
        return [item for item, above in self._ancestors.items() if scope in above]

    def _repo_replaces(self, library_class: str, name: str) -> bool:
        return any(
            Library(library_class) in ancestors and _defines(scope, name)
            for scope, ancestors in self._ancestors.items()
        )

    def _find_ancestors(
        self, scope: Scope, seen: frozenset[Scope]
    ) -> list[Scope | Value]:
        """List a class and its parents in the order Python searches them."""
        if scope in seen:
            return [UNKNOWN]
        order: list[Scope | Value] = [scope]
        assert scope.parent is not None
        for base in _bases(scope):
            value = self._base_class(base, scope.parent)
            if isinstance(value, Class):
                above = self._find_ancestors(value.scope, seen | {scope})
            elif isinstance(value, Library) and value.name in IGNORED_BASES:
                continue
            else:
                above = [value if isinstance(value, Library) else UNKNOWN]
            order = [item for item in order if item not in above] + above
        return order

    def _base_class(self, base: ast.expr, scope: Scope) -> Value:
        if isinstance(base, ast.Subscript):  # Such as Generic[T].
            base = base.value
        return self.evaluate(base, scope) if _is_dotted(base) else UNKNOWN

    # Type hints

    def _from_type_hint(self, hint: ast.expr, scope: Scope) -> Value:
        """Return the kind of object that a type hint describes."""
        match hint:
            case ast.Constant(value=str() as text):
                return self._from_quoted_hint(text, scope)
            case ast.BinOp(left=left, op=ast.BitOr(), right=right):
                return self._from_options([left, right], scope)
            case ast.Subscript(value=generic, slice=inner):
                return self._from_generic_hint(generic, inner, scope)
            case ast.Name() | ast.Attribute():
                return _object_of(self.evaluate(hint, scope))
            case _:
                return UNKNOWN

    def _from_quoted_hint(self, text: str, scope: Scope) -> Value:
        try:
            hint = ast.parse(text, mode="eval").body
        except SyntaxError:
            return UNKNOWN
        return self._from_type_hint(hint, scope)

    def _from_options(self, options: list[ast.expr], scope: Scope) -> Value:
        return _agree(
            self._from_type_hint(option, scope)
            for option in options
            if not _is_none(option)
        )

    def _from_generic_hint(
        self, generic: ast.expr, inner: ast.expr, scope: Scope
    ) -> Value:
        options = inner.elts if isinstance(inner, ast.Tuple) else [inner]
        match self.evaluate(generic, scope):
            case Library(name="typing.Optional" | "typing.Union"):
                return self._from_options(options, scope)
            case Library(name="typing.Annotated"):
                return self._from_type_hint(options[0], scope)
            case Library(name="typing.ClassVar" | "typing.Final"):
                return self._from_type_hint(inner, scope)
            case Library(name="builtins.type" | "typing.Type"):
                described = self._from_type_hint(inner, scope)
                if isinstance(described, Instance):
                    return Class(described.scope, may_be_subclass=True)
                return UNKNOWN
            case value:
                return _object_of(value)


def _object_of(described: Value) -> Value:
    """Turn the class named in a type hint into an object of that class."""
    match described:
        case Class(scope=scope):
            return Instance(scope, may_be_subclass=True)
        case Library(name=name) if name in CONCRETE_TYPING_NAMES:
            return Library(name, is_instance=True)
        case Library(name="builtins.object"):
            return UNKNOWN
        case Library(name=name) if name.startswith(ABSTRACT_TYPE_MODULES):
            return UNKNOWN  # The real object could come from anywhere.
        case Library(name=name):
            return Library(name, is_instance=True)
        case _:
            return UNKNOWN


def _from_definition(scope: Scope) -> Value:
    node = scope.node
    assert not isinstance(node, ast.Module)
    names = {decorator_name(decorator) for decorator in node.decorator_list}
    if not names <= TRANSPARENT_DECORATORS:
        return UNKNOWN
    return Class(scope) if scope.kind is ScopeKind.CLASS else Function(scope)


def _agree(values: Iterable[Value]) -> Value:
    """Return the shared answer, or UNKNOWN when the values differ."""
    different = set(values)
    if len(different) == 1:
        return different.pop()
    if different and all(
        isinstance(value, Library) and value.is_instance for value in different
    ):
        return Library(" or ".join(sorted(value.name for value in different)), True)
    instances = {value.scope for value in different if isinstance(value, Instance)}
    if len(instances) == 1 and all(isinstance(value, Instance) for value in different):
        return Instance(instances.pop(), may_be_subclass=True)
    return UNKNOWN


def _defines(item: Scope | Value, name: str) -> bool:
    if isinstance(item, Unknown):
        return True
    return isinstance(item, Scope) and bool(
        item.names.get(name) or item.self_attributes.get(name)
    )


def _bases(scope: Scope) -> list[ast.expr]:
    assert isinstance(scope.node, ast.ClassDef)
    return scope.node.bases


def _is_dotted(node: ast.expr) -> bool:
    while isinstance(node, ast.Attribute):
        node = node.value
    return isinstance(node, ast.Name)


def _is_none(node: ast.expr | None) -> bool:
    return isinstance(node, ast.Constant) and node.value is None


def _is_assigned_none(binding: Binding) -> bool:
    return (
        isinstance(binding, Assigned)
        and binding.annotation is None
        and _is_none(binding.value)
    )
