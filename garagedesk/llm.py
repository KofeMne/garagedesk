"""The only file that talks to Gemini. Swapping the provider means changing this file.

Retries: the SDK sends a failed request again by itself, waiting about 0.5, 1 and 2 seconds in between.
client() only tells it how often and on which errors. That is safe because a model call writes nothing:
bookings are written by our code, after the customer's click, and that is never retried.
"""
import threading

from google import genai
from google.genai import types

import config
from garagedesk.logs import span

_client = None
_lock = threading.Lock()  # Streamlit runs each customer in a thread: two must not create it at once


def client():
    global _client
    with _lock:
        if _client is None:
            retry = types.HttpRetryOptions(attempts=config.API_ATTEMPTS, http_status_codes=config.RETRY_STATUSES)
            _client = genai.Client(api_key=config.API_KEY, http_options=types.HttpOptions(retry_options=retry))
    return _client


def ask(input, previous_id, instruction, tools):
    """One request to the Interactions API, chained on the previous one."""
    with span("llm.ask", model=config.MODEL) as info:
        reply = client().interactions.create(
            model=config.MODEL,
            system_instruction=instruction,
            tools=tools,
            input=input,
            previous_interaction_id=previous_id,
        )
        info["status"] = reply.status
        info["tool_calls"] = len(function_calls(reply))
    return reply


def read_image(image_b64, mime_type, instruction, question, schema):
    """One request about one image, with the reply in `schema`. Not part of any conversation."""
    with span("llm.read_image", model=config.MODEL, mime=mime_type) as info:
        reply = client().interactions.create(
            model=config.MODEL,
            system_instruction=instruction,
            input=[{"type": "image", "data": image_b64, "mime_type": mime_type},
                   {"type": "text", "text": question}],
            response_format={"type": "text", "mime_type": "application/json", "schema": schema},
        )
        info["status"] = reply.status
    return reply


def write_json(text, instruction, schema):
    """One request about one text, with the reply in `schema`. Not part of any conversation."""
    with span("llm.write_json", model=config.MODEL) as info:
        reply = client().interactions.create(
            model=config.MODEL,
            system_instruction=instruction,
            input=text,
            response_format={"type": "text", "mime_type": "application/json", "schema": schema},
        )
        info["status"] = reply.status
    return reply


def function_calls(reply):
    return [step for step in (reply.steps or []) if step.type == "function_call"]
