"""Look up the repo's modules by their import name."""

import ast
from pathlib import Path

from stepinto.pathfinder.scopes import Scope, ScopeKind, read_scopes
from stepinto.pathfinder.source_files import find_source_files


class ModuleIndex:
    """Every module, class and function found in a repo."""

    def __init__(self, root: Path) -> None:
        self.unreadable: list[Path] = []
        self.scopes: list[Scope] = []
        self._modules: dict[str, list[Scope]] = {}
        for source in find_source_files(root):
            try:
                tree = ast.parse(source.path.read_bytes())
            except (SyntaxError, ValueError, OSError, RecursionError):
                self.unreadable.append(source.path)
                continue
            scopes = read_scopes(tree, source)
            self.scopes.extend(scopes)
            self._modules.setdefault(source.module_name, []).append(scopes[0])

    @property
    def classes(self) -> list[Scope]:
        return [scope for scope in self.scopes if scope.kind is ScopeKind.CLASS]

    @property
    def functions(self) -> list[Scope]:
        return [scope for scope in self.scopes if scope.kind is ScopeKind.FUNCTION]

    def find(self, module_name: str) -> Scope | None:
        """Return the module, or None if it's missing or the name is shared."""
        matches = self._modules.get(module_name, [])
        return matches[0] if len(matches) == 1 else None

    def owns(self, module_name: str) -> bool:
        """Check whether a module's top-level package lives in this repo."""
        top_level = module_name.partition(".")[0]
        return any(name.partition(".")[0] == top_level for name in self._modules)
