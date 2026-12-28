"""Work out which calls only happen sometimes, and when."""

import ast
from collections.abc import Iterable


def find_conditions(function: ast.AST) -> dict[ast.Call, str]:
    """Map each call inside a branch to its condition, such as "if `verbose`"."""
    reader = _ConditionReader()
    reader.visit(function)
    return reader.found


class _ConditionReader(ast.NodeVisitor):
    """Visit a function while remembering the closest branch around us."""

    def __init__(self) -> None:
        self.found: dict[ast.Call, str] = {}
        self._condition: str | None = None

    def visit_Call(self, node: ast.Call) -> None:
        if self._condition:
            self.found[node] = self._condition
        self.generic_visit(node)

    def visit_If(self, node: ast.If) -> None:
        test = ast.unparse(node.test)
        self.visit(node.test)
        self._visit_branch(node.body, f"if `{test}`")
        self._visit_branch(node.orelse, f"unless `{test}`")

    def visit_IfExp(self, node: ast.IfExp) -> None:
        test = ast.unparse(node.test)
        self.visit(node.test)
        self._visit_branch([node.body], f"if `{test}`")
        self._visit_branch([node.orelse], f"unless `{test}`")

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        error = f"`{ast.unparse(node.type)}`" if node.type else "an error"
        self._visit_branch(node.body, f"after {error} is raised")

    def visit_Match(self, node: ast.Match) -> None:
        self.visit(node.subject)
        subject = ast.unparse(node.subject)
        for case in node.cases:
            pattern = ast.unparse(case.pattern)
            branch = [case.guard, *case.body] if case.guard else case.body
            self._visit_branch(branch, f"if `{subject}` matches `{pattern}`")

    def _visit_branch(self, nodes: Iterable[ast.AST], condition: str) -> None:
        outer = self._condition
        self._condition = condition
        for node in nodes:
            self.visit(node)
        self._condition = outer
