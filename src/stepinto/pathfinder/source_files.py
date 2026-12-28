"""Find a repo's Python files and work out their import names."""

import os
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

# Tests and docs define stand-in classes that would blur the real code's paths.
SKIPPED_FOLDERS = frozenset(
    {
        "__pycache__",
        "build",
        "dist",
        "docs",
        "examples",
        "node_modules",
        "site-packages",
        "test",
        "tests",
        "venv",
    }
)


@dataclass(frozen=True)
class SourceFile:
    """One Python file and the name other code uses to import it."""

    path: Path
    module_name: str
    is_package: bool


def find_source_files(root: Path) -> Iterator[SourceFile]:
    """Yield every Python file in the repo, never following links out of it."""
    root = root.resolve()
    for folder, subfolders, filenames in os.walk(root):
        subfolders[:] = sorted(name for name in subfolders if not _is_skipped(name))
        for filename in sorted(filenames):
            path = Path(folder, filename)
            if path.suffix == ".py" and path.resolve().is_relative_to(root):
                yield _describe(path, root)


def _is_skipped(folder_name: str) -> bool:
    return folder_name.startswith(".") or folder_name in SKIPPED_FOLDERS


def _describe(path: Path, root: Path) -> SourceFile:
    is_package = path.name == "__init__.py"
    parts = path.relative_to(_import_root(path, root)).with_suffix("").parts
    if is_package:
        parts = parts[:-1]
    return SourceFile(path, ".".join(parts), is_package)


def _import_root(path: Path, root: Path) -> Path:
    """Return the folder that Python would import this file from."""
    folder = path.parent
    if not (folder / "__init__.py").exists():
        source_folder = root / "src"
        return source_folder if path.is_relative_to(source_folder) else root
    while folder != root and (folder / "__init__.py").exists():
        folder = folder.parent
    return folder
