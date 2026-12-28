from types import SimpleNamespace as Fake

import pytest

from stepinto.models.base import Message, ModelError, Role
from stepinto.models.gemini import GeminiModel, explain


class LibraryError(Exception):
    def __init__(self, status_code, text=""):
        super().__init__(text)
        self.status_code = status_code


def text_event(text):
    return Fake(event_type="step.delta", delta=Fake(type="text", text=text))


def model_with(create):
    model = GeminiModel("fake-key", "some-model")
    model._client = Fake(interactions=Fake(create=create))
    return model


def test_yields_only_the_reply_text():
    events = [
        Fake(event_type="interaction.created"),
        Fake(event_type="step.delta", delta=Fake(type="thought_signature")),
        text_event("Hel"),
        text_event("lo"),
        Fake(event_type="interaction.completed"),
    ]
    model = model_with(lambda **_: events)
    assert list(model.stream_reply([Message(Role.USER, "Hi")], "")) == ["Hel", "lo"]


def test_sends_history_without_storing_it():
    sent = {}
    model = model_with(lambda **request: sent.update(request) or [])
    messages = [Message(Role.USER, "Hi"), Message(Role.MODEL, "Hello")]
    list(model.stream_reply(messages, "Be kind"))
    assert sent["store"] is False
    assert sent["model"] == "some-model"
    assert sent["system_instruction"] == "Be kind"
    assert [step["type"] for step in sent["input"]] == ["user_input", "model_output"]


def test_error_event_becomes_model_error():
    model = model_with(lambda **_: [text_event("a"), Fake(event_type="error")])
    with pytest.raises(ModelError, match="partway"):
        list(model.stream_reply([], ""))


@pytest.mark.parametrize(
    ("error", "advice"),
    [
        (LibraryError(400, "reason: API_KEY_INVALID"), "API key"),
        (LibraryError(403), "API key"),
        (LibraryError(404), "/model"),
        (LibraryError(429), "free limit"),
        (LibraryError(503), "busy"),
        (LibraryError(400, "bad"), "error 400"),
        (OSError("no network"), "internet"),
    ],
)
def test_library_errors_become_advice(error, advice):
    assert advice in explain(error)

    def fail(**_):
        raise error

    with pytest.raises(ModelError) as caught:
        list(model_with(fail).stream_reply([], ""))
    assert caught.value.__cause__ is error
