"""Ask Explore ten questions and compare its answers with hand-written ones.

Run it from the project root with: python -m evals.explore.check_answers
It uses the real Gemini, so it needs a key. Add a model's name to test that one.
"""

import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from evals.pathfinder.repos import fetch, load_answers
from stepinto.conversation import Conversation
from stepinto.explore import explore_mode
from stepinto.models.base import ModelError
from stepinto.models.gemini import DEFAULT_MODEL, GeminiModel
from stepinto.references import REFERENCE, REMOVED, ReferenceChecker
from stepinto.repo.files import RepoFiles
from stepinto.run_log import RunLog
from stepinto.settings import find_api_key

HERE = Path(__file__).parent
RESULTS = HERE / "results"
TARGET = 8

# The free tier allows 15 requests a minute, so more wouldn't finish any sooner.
QUESTIONS_AT_ONCE = 3


def main() -> int:
    model_name = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_MODEL
    api_key = find_api_key()
    if api_key is None:
        print("This check needs a Gemini API key.")
        return 2
    model = GeminiModel(api_key, model_name)
    text = (HERE / "questions.json").read_text(encoding="utf-8")
    questions = json.loads(text)["questions"]
    repos = {
        name: RepoFiles(fetch(name, repo["url"], repo["commit"]))
        for name, repo in load_answers().items()
    }
    folder = RESULTS / time.strftime("%Y-%m-%d_%H-%M-%S")
    folder.mkdir(parents=True)

    def check(numbered: tuple[int, dict]) -> bool:
        number, question = numbered
        log = RunLog(folder / f"{number:02}.jsonl")
        answer = ask(model, repos[question["repo"]], question["question"], log)
        problems = find_problems(answer, question)
        report = f"{'ok   ' if not problems else 'WRONG'}  {question['question']}"
        print("\n       ".join([report, *problems]), flush=True)
        (folder / f"{number:02}.md").write_text(
            f"# {question['question']}\n\n{answer}\n\n"
            f"## Expected\n\n{question['answer']}\n",
            encoding="utf-8",
        )
        return not problems

    with ThreadPoolExecutor(QUESTIONS_AT_ONCE) as pool:
        right = sum(pool.map(check, enumerate(questions, 1)))
    print(f"\n{model_name}: {right} of {len(questions)} right. Target: {TARGET}.")
    print(f"Answers and logs: {folder}")
    return 0 if right >= TARGET else 1


def ask(model: GeminiModel, files: RepoFiles, question: str, log: RunLog) -> str:
    """Ask in a new conversation, so earlier questions can't help."""
    chat = Conversation(model, explore_mode(files), ReferenceChecker(files), log)
    try:
        return chat.ask(question, show_nothing)
    except ModelError as error:
        return f"No answer: {error}"


def show_nothing(activity: str, wait_seconds: int = 0) -> None:
    """Three questions run at once, so their progress would only mix together."""


def find_problems(answer: str, question: dict) -> list[str]:
    problems = [
        f"never mentions any of: {', '.join(words)}"
        for words in question["mentions"]
        if not any(word.lower() in answer.lower() for word in words)
    ]
    places = question["places"]
    if places and not any(points_to(answer, *place) for place in places):
        problems.append("doesn't point to the right code")
    if REMOVED in answer:
        problems.append("had a reference that isn't real")
    return problems


def points_to(answer: str, path: str, first: int, last: int) -> bool:
    """Check whether any reference overlaps the lines we expect."""
    for match in REFERENCE.finditer(answer):
        if match["path"] != path:
            continue
        for part in match["lines"].split(","):
            numbers = [int(number) for number in re.findall(r"\d+", part)]
            if numbers[0] <= last and numbers[-1] >= first:
                return True
    return False


if __name__ == "__main__":
    sys.exit(main())
