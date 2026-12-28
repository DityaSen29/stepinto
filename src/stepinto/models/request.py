"""Send one request to a model, with a time limit and a log entry."""

import time
from collections.abc import Sequence
from dataclasses import dataclass

from stepinto.background import NoResponseError, call_in_background
from stepinto.models.base import ChatModel, ModelError, Reply, Step
from stepinto.run_log import RunLog
from stepinto.tool import Tool


@dataclass(frozen=True)
class Request:
    steps: Sequence[Step]
    instructions: str
    tools: Sequence[Tool] = ()


def send(
    request: Request, model: ChatModel, log: RunLog, time_limit_seconds: float
) -> Reply:
    """Return the model's reply, or raise ModelError."""
    started = time.monotonic()
    try:
        reply = call_in_background(
            lambda: model.reply(request.steps, request.instructions, request.tools),
            time_limit_seconds,
        )
    except NoResponseError as error:
        raise ModelError(
            "The model took too long to answer. Try again, or switch with /model."
        ) from error
    log.record(
        "model",
        seconds=round(time.monotonic() - started, 1),
        input_tokens=reply.input_tokens,
        output_tokens=reply.output_tokens,
    )
    return reply


def text_of(reply: Reply) -> str:
    if not reply.text:
        raise ModelError("The model sent an empty answer. Try asking again.")
    return reply.text
