import pytest

from stepinto import conversation
from stepinto.conversation import Conversation
from stepinto.models.base import Message, ModelError, Role


class FakeModel:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.received = []

    def stream_reply(self, messages, instructions):
        self.received.append(list(messages))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        yield from reply


def test_sends_the_whole_conversation_each_time():
    model = FakeModel(["Hel", "lo"], ["Bye"])
    chat = Conversation(model)
    assert "".join(chat.ask("Hi")) == "Hello"
    list(chat.ask("Leaving"))
    assert model.received[1] == [
        Message(Role.USER, "Hi"),
        Message(Role.MODEL, "Hello"),
        Message(Role.USER, "Leaving"),
    ]


def test_failed_question_is_not_remembered():
    chat = Conversation(FakeModel(ModelError("busy"), ["ok"]))
    with pytest.raises(ModelError, match="busy"):
        list(chat.ask("one"))
    assert chat.messages == ()
    list(chat.ask("two"))
    assert [message.text for message in chat.messages] == ["two", "ok"]


def test_stopped_answer_is_not_remembered():
    chat = Conversation(FakeModel(["a", "b", "c"]))
    answer = chat.ask("one")
    next(answer)
    answer.close()
    assert chat.messages == ()


def test_empty_answer_is_an_error():
    with pytest.raises(ModelError, match="empty"):
        list(Conversation(FakeModel([" "])).ask("one"))


def test_slow_model_gives_a_clear_error(monkeypatch):
    monkeypatch.setattr(conversation, "TIME_LIMIT_SECONDS", 0)
    with pytest.raises(ModelError, match="too long"):
        list(Conversation(FakeModel(["late"])).ask("one"))
