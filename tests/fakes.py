"""Stand-ins shared by the tests."""

from stepinto.models.base import Message, Reply, Role


def says(text):
    return Reply((Message(Role.MODEL, text),))


def calls(*tool_calls):
    return Reply(tool_calls)


class FakeModel:
    """Gives prepared replies and remembers what it was sent."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.requests = []

    def reply(self, steps, instructions, tools):
        self.requests.append((tuple(steps), instructions, tools))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply
