"""Talk to the real Gemini. Run with: pytest -m live"""

import pytest
from dotenv import dotenv_values

from stepinto.conversation import Conversation
from stepinto.models.base import ModelError
from stepinto.models.gemini import GeminiModel

pytestmark = pytest.mark.live


def test_remembers_the_conversation(request):
    key = dotenv_values(request.config.rootpath / ".env").get("GEMINI_API_KEY")
    if not key:
        pytest.skip("no key in .env")
    chat = Conversation(GeminiModel(key))
    list(chat.ask("My function is called load_biscuit. Reply with just: ok"))
    reply = "".join(chat.ask("What is my function called? Just the name."))
    assert "load_biscuit" in reply


def test_bad_key_gives_clear_advice():
    with pytest.raises(ModelError, match="API key"):
        list(Conversation(GeminiModel("not-a-real-key")).ask("Hi"))
