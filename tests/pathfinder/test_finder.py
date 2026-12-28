"""Each test gives the path finder a tiny repo and checks where calls go."""

import pytest

from stepinto.pathfinder import Certainty, Location, PathFinder


def names(calls):
    return [call.target.name if call.target else call.certainty.value for call in calls]


def only(calls):
    [call] = calls
    return names([call])[0]


class TestFunctions:
    def test_finds_function_in_same_file(self, calls_from):
        calls = calls_from("def helper(): ...\ndef start():\n    helper()\n")
        assert names(calls) == ["app.main.helper"]
        assert calls[0].line == 3
        assert calls[0].target.line == 1

    @pytest.mark.parametrize(
        "code",
        [
            "from .tools import run\ndef start(): run()",
            "from app.tools import run as go\ndef start(): go()",
            "from . import tools\ndef start(): tools.run()",
            "import app.tools\ndef start(): app.tools.run()",
            "import app.tools as t\ndef start(): t.run()",
            "def start():\n    from .tools import run\n    run()",
        ],
    )
    def test_follows_every_import_style(self, calls_from, code):
        assert only(calls_from(code, tools="def run(): ...")) == "app.tools.run"

    def test_follows_reexported_name(self, calls_from):
        calls = calls_from(
            "from .public import run\ndef start(): run()",
            public="from .private import run",
            private="def run(): ...",
        )
        assert only(calls) == "app.private.run"

    def test_finds_nested_function(self, calls_from):
        calls = calls_from("def start():\n    def inner(): ...\n    inner()")
        assert only(calls) == "app.main.start.<locals>.inner"

    def test_lists_inner_calls_first(self, calls_from):
        code = "def a(x): ...\ndef b(): ...\ndef start(): a(b())"
        assert names(calls_from(code)) == ["app.main.b", "app.main.a"]

    def test_ignores_calls_inside_nested_functions(self, calls_from):
        code = "def a(): ...\ndef start():\n    def later(): a()\n    f = lambda: a()"
        assert calls_from(code) == []

    def test_context_manager_still_leads_to_its_body(self, calls_from):
        code = (
            "from contextlib import contextmanager\n"
            "@contextmanager\ndef opened(): yield\n"
            "def start():\n    with opened(): ..."
        )
        assert only(calls_from(code)) == "app.main.opened"


class TestLibraries:
    @pytest.mark.parametrize(
        "code",
        [
            "def start(): print()",
            "import os\ndef start(): os.path.join()",
            "from json import loads\ndef start(): loads()",
            "def start(): ', '.join([])",
            "def start(text: str): text.upper()",
            "from pathlib import Path\ndef start(p: Path | None): p.exists()",
        ],
    )
    def test_library_calls_leave_the_repo(self, calls_from, code):
        assert only(calls_from(code)) == "library"


class TestClasses:
    def test_creating_an_object_reaches_init(self, calls_from):
        code = "class A:\n    def __init__(self): ...\ndef start(): A()"
        assert only(calls_from(code)) == "app.main.A.__init__"

    def test_class_without_init_reaches_the_class(self, calls_from):
        assert only(calls_from("class A: ...\ndef start(): A()")) == "app.main.A"

    def test_method_on_self(self, calls_from):
        code = "class A:\n    def go(self): ...\n    def start(self): self.go()"
        assert only(calls_from(code)) == "app.main.A.go"

    @pytest.mark.parametrize(
        "body",
        [
            "def start(a: A): a.go()",
            "def start(a: 'A | None'): a.go()",
            "from typing import Optional\ndef start(a: Optional[A]): a.go()",
            "def start():\n    a = make()\n    a.go()",
            "def start(): make().go()",
            "async def make2() -> A: ...\nasync def start(): (await make2()).go()",
        ],
    )
    def test_uses_type_hints(self, calls_from, body):
        code = f"class A:\n    def go(self): ...\ndef make() -> A: ...\n{body}"
        assert names(calls_from(code))[-1] == "app.main.A.go"

    def test_remembers_type_of_new_object(self, calls_from):
        code = "class A:\n    def go(self): ...\ndef start():\n    a = A()\n    a.go()"
        assert names(calls_from(code)) == ["app.main.A", "app.main.A.go"]

    def test_remembers_objects_stored_on_self(self, calls_from):
        code = (
            "class A:\n    def go(self): ...\n"
            "class B:\n    def __init__(self): self.a = A()\n"
            "    def start(self): self.a.go()"
        )
        assert only(calls_from(code)) == "app.main.A.go"

    def test_finds_inherited_method(self, calls_from):
        code = (
            "class A:\n    def go(self): ...\n"
            "class B(A):\n    def start(self): self.go()"
        )
        assert only(calls_from(code)) == "app.main.A.go"

    def test_super_reaches_parent(self, calls_from):
        code = (
            "class A:\n    def start2(self): ...\n"
            "class B(A):\n    def start(self): super().start2()"
        )
        assert names(calls_from(code)) == ["library", "app.main.A.start2"]


class TestUnknown:
    """When more than one answer is possible, the finder must not pick one."""

    @pytest.mark.parametrize(
        "code",
        [
            pytest.param("def start(callback): callback()", id="parameter"),
            pytest.param(
                "def a(): ...\ndef start(a): a()", id="parameter-hides-function"
            ),
            pytest.param(
                "import sys\nif sys.platform:\n    def a(): ...\n"
                "else:\n    def a(): ...\ndef start(): a()",
                id="two-definitions",
            ),
            pytest.param(
                "def deco(f): ...\n@deco\ndef a(): ...\ndef start(): a()",
                id="unfamiliar-decorator",
            ),
            pytest.param(
                "class A:\n    def go(self): ...\n    def start(self): self.go()\n"
                "class B(A):\n    def go(self): ...",
                id="subclass-has-its-own",
            ),
            pytest.param(
                "class A:\n    def start(self): self.go()\n"
                "    def __init__(self, go): self.go = go",
                id="function-stored-on-self",
            ),
            pytest.param(
                "def a(): ...\ndef start(items):\n    for a in items: a()",
                id="loop-variable",
            ),
            pytest.param(
                "class A:\n    @property\n    def go(self): ...\n"
                "    def start(self): self.go()",
                id="property",
            ),
            pytest.param("from .gone import *\ndef start(): a()", id="star-import"),
            pytest.param("from .gone import a\ndef start(): a()", id="missing-file"),
            pytest.param(
                "from typing import Any\ndef start(a: Any): a.go()", id="any-type"
            ),
            pytest.param("def start():\n    a = a\n    a()", id="defined-by-itself"),
            pytest.param(
                "import io\nclass Mine(io.BytesIO):\n    def write(self): ...\n"
                "def start(f: io.BytesIO): f.write()",
                id="repo-extends-library-class",
            ),
        ],
    )
    def test_says_unknown(self, calls_from, code):
        assert only(calls_from(code)) == "unknown"


class TestReadingRepos:
    def test_unreadable_file_is_reported_not_fatal(self, write_repo):
        finder = PathFinder(write_repo({"bad.py": "def (", "ok.py": "def a(): ..."}))
        assert [path.name for path in finder.unreadable_files] == ["bad.py"]
        assert [function.name for function in finder.functions()] == ["ok.a"]

    def test_skips_tests_and_hidden_folders(self, write_repo):
        code = "def a(): ..."
        files = {"tests/t.py": code, ".venv/v.py": code, "app.py": code}
        finder = PathFinder(write_repo(files))
        assert [function.name for function in finder.functions()] == ["app.a"]

    def test_src_folder_is_not_part_of_import_name(self, write_repo):
        finder = PathFinder(write_repo({"src/tool.py": "def a(): ..."}))
        assert [function.name for function in finder.functions()] == ["tool.a"]

    def test_never_runs_the_code(self, write_repo):
        root = write_repo({"app.py": "raise SystemExit('this ran')\ndef a(): ..."})
        assert len(PathFinder(root).functions()) == 1

    def test_does_not_follow_links_out_of_the_repo(self, write_repo, tmp_path_factory):
        outside = tmp_path_factory.mktemp("outside") / "secret.py"
        outside.write_text("def secret(): ...")
        root = write_repo({"app.py": "def a(): ..."})
        try:
            (root / "link.py").symlink_to(outside)
        except OSError:
            pytest.skip("this computer does not allow creating links")
        assert [f.name for f in PathFinder(root).functions()] == ["app.a"]

    def test_class_that_inherits_from_itself_does_not_hang(self, calls_from):
        code = "class A(A):\n    def start(self): self.go()"
        assert only(calls_from(code)) == "unknown"

    def test_asking_about_a_missing_function_is_an_error(self, write_repo):
        root = write_repo({"app.py": "def a(): ..."})
        with pytest.raises(ValueError, match="nope"):
            PathFinder(root).calls_from(Location("nope", root / "app.py", 1))

    def test_certainty_is_recorded(self, calls_from):
        [call] = calls_from("def start(): print()")
        assert call.certainty is Certainty.LIBRARY
        assert call.target is None
