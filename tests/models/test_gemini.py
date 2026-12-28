from functools import cache
from types import SimpleNamespace as Fake

import pytest

from stepinto.models.base import (
    LimitReachedError,
    Message,
    ModelError,
    Role,
    Thought,
    ToolCall,
    ToolResult,
)
from stepinto.models.gemini import GeminiModel
from stepinto.tool import Parameter, Tool


class LibraryError(Exception):
    def __init__(self, status_code, text="", **headers):
        super().__init__(text)
        self.status_code = status_code
        self.response = Fake(headers=headers)


@cache
def shared_model():
    """Creating a real client is slow, and each test replaces it anyway."""
    return GeminiModel("fake-key", "some-model")


def model_with(create):
    model = shared_model()
    model._client = Fake(interactions=Fake(create=create))
    return model


def interaction(*steps):
    usage = Fake(total_input_tokens=10, total_output_tokens=5)
    return Fake(steps=list(steps), usage=usage)


def test_understands_each_kind_of_step():
    text = Fake(type="text", text="Hello")
    received = interaction(
        Fake(type="thought", signature="sealed"),
        Fake(type="function_call", id="1", name="search", arguments={"text": "a"}),
        Fake(type="something_new"),
        Fake(type="model_output", content=[text, Fake(type="image")]),
    )
    reply = model_with(lambda **_: received).reply([], "", [])
    call = ToolCall("1", "search", {"text": "a"})
    assert reply.steps == (Thought("sealed"), call, Message(Role.MODEL, "Hello"))
    assert reply.text == "Hello"
    assert reply.tool_calls == [call]
    assert (reply.input_tokens, reply.output_tokens) == (10, 5)


def test_sends_every_step_without_storing_it():
    sent = {}
    model = model_with(lambda **request: sent.update(request) or interaction())
    call = ToolCall("1", "search", {"text": "a"})
    steps = [
        Message(Role.USER, "Hi"),
        Thought("sealed"),
        call,
        ToolResult(call, "Found it"),
        Message(Role.MODEL, "Hello"),
    ]
    model.reply(steps, "Be kind", [])
    assert sent["store"] is False
    assert sent["model"] == "some-model"
    assert sent["system_instruction"] == "Be kind"
    assert [step["type"] for step in sent["input"]] == [
        "user_input",
        "thought",
        "function_call",
        "function_result",
        "model_output",
    ]
    assert sent["input"][3]["call_id"] == "1"


def test_describes_tools():
    sent = {}
    model = model_with(lambda **request: sent.update(request) or interaction())
    parameters = (Parameter("text", str, "What", is_required=True),)
    tool = Tool("search", "Find text", "Searching", parameters, lambda text: "")
    model.reply([], "", [tool])
    assert sent["tools"] == [
        {
            "type": "function",
            "name": "search",
            "description": "Find text",
            "parameters": {
                "type": "object",
                "properties": {"text": {"type": "string", "description": "What"}},
                "required": ["text"],
            },
        }
    ]


@pytest.mark.parametrize(
    ("error", "advice"),
    [
        (LibraryError(400, "reason: API_KEY_INVALID"), "API key"),
        (LibraryError(403), "API key"),
        (LibraryError(404), "/model"),
        (LibraryError(429), "free limit"),
        (LibraryError(503), "busy"),
        (LibraryError(400, "bad"), "error 400"),
        (
            ValueError("surprise"),
            "unexpected went wrong while asking Gemini (ValueError)",
        ),
    ],
)
def test_library_errors_become_advice(error, advice):
    def fail(**_):
        raise error

    with pytest.raises(ModelError) as caught:
        model_with(fail).reply([], "", [])
    assert advice in str(caught.value)
    assert caught.value.__cause__ is error


@pytest.mark.parametrize(
    ("headers", "seconds", "when"),
    [
        ({"retry-after": "44"}, 44, "in 44 seconds"),
        ({"retry-after": "600"}, 600, "in about 10 minutes"),
        ({"retry-after": "78714"}, 78714, "in about 22 hours"),
        ({}, None, "later"),
        ({"retry-after": "Mon, 1 Jan"}, None, "later"),
    ],
)
def test_limit_says_how_long_to_wait(headers, seconds, when):
    def fail(**_):
        raise LibraryError(429, **headers)

    with pytest.raises(LimitReachedError) as caught:
        model_with(fail).reply([], "", [])
    assert caught.value.retry_after_seconds == seconds
    assert f"Try again {when}, or" in str(caught.value)
