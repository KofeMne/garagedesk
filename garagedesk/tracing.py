"""Langfuse: one trace per answer, with the model calls and the tool calls inside it.

The only file that talks to Langfuse. agent.reply() opens the trace; whatever runs inside it (llm.py,
tools.run_tool) becomes its child, because Langfuse keeps track of the observation that is open.

What we never send: the customer's message, the model's answer, tool arguments and results, error texts.
All of them can hold a name or a phone number, and no filter finds every name in free text. So nothing is
filtered: we send only the technical values listed in the code (model, tokens, status, counts).

Langfuse is optional. Without keys nothing is sent, and a failure in here is logged and then ignored:
the customer gets the answer either way. The SDK sends from a background thread, so nobody waits for it.
"""
import threading
from contextlib import contextmanager

from langfuse import Langfuse
from opentelemetry.sdk.trace import TracerProvider

import config
from garagedesk.errors import status_code
from garagedesk.logs import fields, log

_client = None
_started = False
_client_lock = threading.Lock()  # as in llm.py: two customers must not create it at once


def client():
    """The connection to Langfuse, created on the first call, or None: no keys, or it could not start."""
    global _client, _started
    with _client_lock:
        if not _started:
            _started = True  # also when it fails: one warning, not one per message
            if config.LANGFUSE_PUBLIC_KEY and config.LANGFUSE_SECRET_KEY:
                try:
                    # A provider of its own: spans from other libraries never reach Langfuse through it.
                    _client = Langfuse(public_key=config.LANGFUSE_PUBLIC_KEY, secret_key=config.LANGFUSE_SECRET_KEY,
                                       base_url=config.LANGFUSE_BASE_URL, tracer_provider=TracerProvider())
                except Exception as error:
                    warn("start", error)
    return _client


def warn(step, error):
    log.warning("langfuse failed %s", fields(step=step, error=type(error).__name__))


@contextmanager
def observe(name, kind, **start_values):
    """Record a block in Langfuse: `kind` is "agent", "generation" (a model call) or "tool". Langfuse measures
    the time. The block adds what it learns to the dict it gets: metadata, usage_details, level...
    An error in the block is recorded by type and HTTP status, then goes on up."""
    values = {"metadata": {}}
    opened = _open(name, kind, start_values)
    try:
        yield values
    except Exception as error:
        values["level"] = "ERROR"
        values["status_message"] = fields(error=type(error).__name__, status=status_code(error))
        raise
    finally:
        _close(opened, values)


def _open(name, kind, start_values):
    """(the SDK's context manager, the observation), or None when there is nothing to record to."""
    try:
        langfuse = client()
        if langfuse is None:
            return None
        manager = langfuse.start_as_current_observation(name=name, as_type=kind, **start_values)
        return manager, manager.__enter__()
    except Exception as error:
        warn("open", error)
        return None


def _close(opened, values):
    if opened is None:
        return
    manager, observation = opened
    try:
        observation.update(**values)
    except Exception as error:
        warn("update", error)
    try:
        # Never pass the block's exception on: the SDK would record its text, which can quote the customer.
        manager.__exit__(None, None, None)
    except Exception as error:
        warn("close", error)


def usage(interaction):
    """The tokens of one model call, under Langfuse's names. Thinking is billed as output, so it counts as output."""
    used = getattr(interaction, "usage", None)
    if used is None:
        return {}

    def count(name):
        return getattr(used, f"total_{name}", None) or 0  # a field can be missing: that must not break the answer
    return {"input": count("input_tokens"), "output": count("output_tokens") + count("thought_tokens"),
            "total": count("tokens")}
