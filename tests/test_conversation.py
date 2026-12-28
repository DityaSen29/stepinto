import json

import pytest
from fakes import FakeModel, calls, says

from stepinto import agent_loop, toolbox
from stepinto.conversation import Conversation
from stepinto.explore import explore_mode
from stepinto.models.base import (
    LimitReachedError,
    Message,
    ModelError,
    Reply,
    Role,
    Thought,
    ToolCall,
    ToolResult,
)
from stepinto.references import ReferenceChecker
from stepinto.repo.files import RepoFiles
from stepinto.run_log import RunLog


@pytest.fixture
def start(write_repo, tmp_path_factory):
    """Start a conversation about a repo with one small file."""
    files = RepoFiles(write_repo({"notes.py": "def add():\n    save()\n"}))
    log = RunLog(tmp_path_factory.mktemp("logs") / "log.jsonl")

    def begin(*replies):
        return Conversation(
            FakeModel(*replies), explore_mode(files), ReferenceChecker(files), log
        )

    return begin


def ask(chat, question):
    return chat.ask(question, lambda activity: None)


def read(id="1", **arguments):
    return ToolCall(id, "read_file", {"path": "notes.py", **arguments})


def results_sent(chat):
    """The tool results in the latest request."""
    steps, _, _ = chat.model.requests[-1]
    return [step for step in steps if isinstance(step, ToolResult)]


def logged(chat):
    text = chat._log.path.read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines()]


# Remembering the chat


def test_sends_the_whole_conversation_each_time(start):
    chat = start(says("Hello"), says("Bye"))
    assert ask(chat, "Hi") == "Hello"
    ask(chat, "Leaving")
    steps, _, _ = chat.model.requests[1]
    assert steps == (
        Message(Role.USER, "Hi"),
        Message(Role.MODEL, "Hello"),
        Message(Role.USER, "Leaving"),
    )


def test_failed_question_is_not_remembered(start):
    chat = start(ModelError("busy"), says("ok"))
    with pytest.raises(ModelError, match="busy"):
        ask(chat, "one")
    assert chat.messages == ()
    ask(chat, "two")
    assert [message.text for message in chat.messages] == ["two", "ok"]


def test_empty_answer_is_an_error(start):
    with pytest.raises(ModelError, match="empty"):
        ask(start(says(" ")), "one")


def test_slow_model_gives_a_clear_error(start, monkeypatch):
    monkeypatch.setattr(agent_loop, "TIME_LIMIT_SECONDS", 0)
    with pytest.raises(ModelError, match="too long"):
        ask(start(says("late")), "one")


# Using tools


def test_runs_tools_until_the_model_answers(start):
    thought = Thought("sealed")
    chat = start(Reply((thought, read())), says("It saves, see notes.py:2."))
    activities = []
    answer = chat.ask("What does add do?", activities.append)
    assert answer == "It saves, see notes.py:2."
    assert activities == ["Reading notes.py"]
    steps, _, _ = chat.model.requests[1]
    assert steps[1:3] == (thought, read())
    assert "2:     save()" in steps[3].text
    # The tool result isn't kept for the next question.
    assert [type(message) for message in chat.messages] == [Message, Message]


def test_progress_names_the_file_whatever_the_argument_order(start):
    call = ToolCall("1", "read_file", {"end_line": 2, "path": "notes.py"})
    activities = []
    start(calls(call), says("ok")).ask("one", activities.append)
    assert activities == ["Reading notes.py"]


def test_tool_problems_go_back_to_the_model(start):
    unknown = ToolCall("1", "delete_everything", {})
    missing = ToolCall("2", "read_file", {"path": "nope.py"})
    chat = start(calls(unknown, missing), says("Sorry"))
    ask(chat, "one")
    results = results_sent(chat)
    assert all(result.is_error for result in results)
    assert "no tool called delete_everything" in results[0].text
    assert "no file called nope.py" in results[1].text


def test_identical_calls_run_only_once(start):
    chat = start(calls(read("1")), calls(read("2")), says("ok"))
    ask(chat, "one")
    first, second = results_sent(chat)
    assert not first.is_error
    assert second.is_error
    assert "already did exactly this" in second.text


def test_same_call_is_allowed_in_the_next_question(start):
    chat = start(calls(read()), says("ok"), calls(read()), says("ok"))
    ask(chat, "one")
    ask(chat, "two")
    assert not results_sent(chat)[0].is_error


def test_stops_offering_tools_at_the_limit(start, monkeypatch):
    monkeypatch.setattr(toolbox, "MAX_CALLS", 2)
    many = calls(*(read(str(line), start_line=line) for line in (1, 2, 3)))
    chat = start(many, says("Best guess"))
    assert ask(chat, "one") == "Best guess"
    assert [result.is_error for result in results_sent(chat)] == [False, False, True]
    steps, _, tools = chat.model.requests[-1]
    assert tools == ()
    assert "no tool calls left" in steps[-1].text


def test_asking_for_a_tool_after_the_limit_is_refused(start, monkeypatch):
    monkeypatch.setattr(toolbox, "MAX_CALLS", 1)
    chat = start(calls(read("1")), calls(read("2")), says("Best guess"))
    assert ask(chat, "one") == "Best guess"
    refused = results_sent(chat)[-1]
    assert refused.is_error
    assert refused.call.id == "2"


def test_model_that_never_answers_cannot_loop_forever(start, monkeypatch):
    monkeypatch.setattr(toolbox, "MAX_CALLS", 3)
    chat = start(*[calls(read())] * 20)
    with pytest.raises(ModelError):
        ask(chat, "one")
    assert len(chat.model.requests) == 3 + agent_loop.MAX_FINAL_TRIES


def test_long_results_are_cut(start, monkeypatch):
    monkeypatch.setattr(toolbox, "MAX_RESULT_CHARACTERS", 10)
    chat = start(calls(read()), says("ok"))
    ask(chat, "one")
    assert results_sent(chat)[0].text.endswith("Ask for a smaller part.)")


# Free limits


def test_waits_for_the_limit_and_says_so(start, monkeypatch):
    waits = []
    monkeypatch.setattr(agent_loop.time, "sleep", waits.append)
    chat = start(LimitReachedError("used up", 44), says("ok"))
    activities = []
    assert chat.ask("one", activities.append) == "ok"
    assert waits == [44]
    assert activities == ["Free limit reached, waiting 44 seconds", "Thinking"]


@pytest.mark.parametrize("seconds", [None, 3600])
def test_does_not_wait_for_a_daily_limit(start, seconds):
    with pytest.raises(ModelError, match="used up"):
        ask(start(LimitReachedError("used up", seconds)), "one")


def test_does_not_wait_forever(start, monkeypatch):
    monkeypatch.setattr(agent_loop.time, "sleep", lambda seconds: None)
    chat = start(*[LimitReachedError("used up", 1)] * 10)
    with pytest.raises(ModelError, match="used up"):
        ask(chat, "one")
    assert len(chat.model.requests) == 4


# Checking references


def test_model_gets_one_chance_to_fix_a_reference(start):
    chat = start(says("See notes.py:99."), says("See notes.py:1."))
    assert ask(chat, "one") == "See notes.py:1."
    steps, _, _ = chat.model.requests[1]
    assert "notes.py:99" in steps[-1].text
    assert [message.text for message in chat.messages] == ["one", "See notes.py:1."]


@pytest.mark.parametrize("second", [says("See notes.py:98."), ModelError("busy")])
def test_wrong_references_are_never_shown(start, second):
    chat = start(says("See notes.py:99."), second)
    assert ask(chat, "one") == "See (reference removed)."


# Logging


def test_logs_each_step_without_file_contents(start):
    chat = start(calls(read()), says("ok"))
    ask(chat, "one")
    events = logged(chat)
    assert [event["event"] for event in events] == [
        "question",
        "model",
        "tool",
        "model",
        "answer",
    ]
    assert events[2]["arguments"] == {"path": "notes.py"}
    assert "save()" not in json.dumps(events)


def test_logs_errors_without_private_details(start):
    error = ModelError("Gemini is busy.")
    error.__cause__ = ValueError("contains my-secret-key")
    chat = start(error)
    with pytest.raises(ModelError):
        ask(chat, "one")
    assert logged(chat)[-1]["cause"] == "ValueError"
    assert "my-secret-key" not in json.dumps(logged(chat))


def test_answers_even_if_the_log_cannot_be_written(start, tmp_path):
    chat = start(says("ok"))
    chat._log.path = tmp_path / "notes.py" / "log.jsonl"  # Inside a file.
    assert ask(chat, "one") == "ok"
