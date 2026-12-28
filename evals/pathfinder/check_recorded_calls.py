"""Compare the path finder with calls recorded while a repo's own tests run.

This runs code from the two pinned repos, which StepInto itself never does.
Run it with: python evals/pathfinder/check_recorded_calls.py
"""

import json
import os
import subprocess
import tempfile
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from repos import HERE, fetch, load_answers

from stepinto.pathfinder import Call, Certainty, PathFinder

# Where a call was made: file, function name and line.
Site = tuple[Path, str, int]


def main() -> None:
    repos = load_answers()
    with ThreadPoolExecutor() as pool:
        reports = pool.map(check_repo, repos, repos.values())
    for report in reports:
        print(report)


def check_repo(name: str, repo: dict) -> str:
    folder = fetch(name, repo["url"], repo["commit"])
    recorded = record_calls(folder)
    results: Counter[str] = Counter()
    problems = []
    finder = PathFinder(folder)
    for function in finder.functions():
        for call in finder.calls_from(function):
            site = (function.path, function.name, call.line)
            reached = matching_calls(call, recorded.get(site, set()))
            if not reached:
                continue
            result = judge(call, reached)
            results[result] += 1
            if result == "wrong":
                claimed = call.target.name if call.target else "a library"
                problems.append(
                    f"  WRONG {function.name}:{call.line} said {claimed}, "
                    f"really {', '.join(sorted(reached))}"
                )
    return summary(name, results, problems)


def record_calls(folder: Path) -> dict[Site, set[str]]:
    """Run the repo's tests and return what each line was seen calling."""
    source = folder / "src"
    with tempfile.TemporaryDirectory() as temporary:
        output = Path(temporary, "calls.json")
        environment = os.environ | {
            "PYTHONPATH": str(HERE),
            "RECORD_SOURCE_FOLDER": str(source),
            "RECORD_OUTPUT_FILE": str(output),
        }
        command = ["uv", "run", "--no-project", "--with-editable", str(folder)]
        command += ["--with", "pytest", "--with", "click", "--with", "sh"]
        command += ["pytest", "-q", "-p", "call_recorder", "-p", "no:cacheprovider"]
        run = subprocess.run(
            [*command, "tests"],
            cwd=folder,
            env=environment,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if not output.exists():
            raise RuntimeError(f"Tests did not run in {folder}:\n{run.stderr[-2000:]}")
        entries = json.loads(output.read_text(encoding="utf-8"))
    sites = defaultdict(set)
    for caller_file, caller, line, called_file, called in entries:
        site = (Path(caller_file), full_name(caller_file, caller, source), line)
        sites[site].add(full_name(called_file, called, source))
    return sites


def full_name(filename: str, name: str, source: Path) -> str:
    parts = Path(filename).relative_to(source).with_suffix("").parts
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join([*parts, name])


def matching_calls(call: Call, reached: set[str]) -> set[str]:
    """Keep the recorded calls that this piece of code could have made.

    One line can hold several calls, so match on the name written in the code.
    """
    written = call.text.rpartition(".")[2]
    return {
        name
        for name in reached
        if name.rpartition(".")[2] == written or name.endswith(f".{written}.__init__")
    }


def judge(call: Call, reached: set[str]) -> str:
    if call.certainty is Certainty.UNKNOWN:
        return "unknown"
    if call.target and reached == {call.target.name}:
        return "correct"
    return "wrong"


def summary(name: str, results: Counter[str], problems: list[str]) -> str:
    total = results.total()
    claimed = results["correct"] + results["wrong"]
    lines = [
        f"\n{name}: {total} calls checked against real runs",
        f"  Found   {results['correct']} ({results['correct'] / total:.0%})",
        f"  Unknown {results['unknown']} ({results['unknown'] / total:.0%})",
        f"  Wrong   {results['wrong']} of {claimed} it was sure about "
        f"({results['wrong'] / claimed:.1%})",
    ]
    return "\n".join([*lines, *problems])


if __name__ == "__main__":
    main()
