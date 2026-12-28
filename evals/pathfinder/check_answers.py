"""Compare the path finder with the hand-written answers.

Run it with: python evals/pathfinder/check_answers.py
"""

from collections import Counter

from repos import fetch, load_answers

from stepinto.pathfinder import Certainty, PathFinder

Step = tuple[int, str]


def main() -> None:
    expected_total = found_total = claimed_total = 0
    for name, repo in load_answers().items():
        finder = PathFinder(fetch(name, repo["url"], repo["commit"]))
        print(f"\n{name}")
        for function, answers in repo["functions"].items():
            expected = Counter((line, target) for line, target in answers)
            claimed = claimed_steps(finder, function, expected)
            found = expected & claimed
            expected_total += expected.total()
            found_total += found.total()
            claimed_total += claimed.total()
            print(f"  {found.total()}/{expected.total()}  {function}")
            for line, target in sorted((expected - found).elements()):
                print(f"       missed line {line}: {target}")
            for line, target in sorted((claimed - found).elements()):
                print(f"       WRONG  line {line}: {target}")
    wrong_total = claimed_total - found_total
    print(f"\nFound {found_total} of {expected_total} calls inside the repos")
    print(f"Wrong {wrong_total} of {claimed_total} steps called certain")


def claimed_steps(
    finder: PathFinder, function: str, expected: Counter[Step]
) -> Counter[Step]:
    """Return the certain steps from the version of the function we labelled."""
    versions = [item for item in finder.functions() if item.name == function]
    if not versions:
        raise LookupError(f"The path finder did not list {function}")
    results = [
        Counter(
            (call.line, call.target.name)
            for call in finder.calls_from(version)
            if call.certainty is Certainty.CERTAIN and call.target
        )
        for version in versions
    ]
    # A function can be defined once per operating system. Use the closest one.
    return max(results, key=lambda steps: (steps & expected).total())


if __name__ == "__main__":
    main()
