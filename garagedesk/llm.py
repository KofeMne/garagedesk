"""The only file that talks to Gemini. Swapping the provider means changing this file.

Retries: the SDK sends a failed request again by itself, waiting about 0.5, 1 and 2 seconds in between.
client() only tells it how often and on which errors. That is safe because a model call writes nothing:
bookings are written by our code, after the customer's click, and that is never retried (the course's rule
"retry only what is safe to repeat": Week 5, Session 2, section 3). client() also sets how long to wait for
one answer.

What Gemini sends back is called `interaction`, as in the course labs.
"""
import threading

from google import genai
from google.genai import types

import config
from garagedesk import tracing
from garagedesk.logs import span

_client = None
_client_lock = threading.Lock()  # Streamlit runs each customer in a thread: two must not create it at once


def client():
    """The connection to Gemini, created on the first call and then reused."""
    global _client
    with _client_lock:
        if _client is None:
            retry_options = types.HttpRetryOptions(attempts=config.API_ATTEMPTS,
                                                   http_status_codes=config.RETRY_STATUSES)
            http_options = types.HttpOptions(retry_options=retry_options,
                                             timeout=config.API_TIMEOUT * 1000)  # milliseconds
            _client = genai.Client(api_key=config.API_KEY, http_options=http_options)
    return _client


def ask(model_input, previous_id, instruction, tools):
    """One request to the Interactions API, chained on the previous one. `model_input` is the customer's message,
    or the results of the tools. The instruction and the tools go with every request: previous_interaction_id
    carries the conversation, not the settings (Week 6, Session 1, section 4)."""
    with (span("llm.ask", model=config.MODEL) as log_values,
          tracing.observe("llm.ask", "generation", model=config.MODEL) as trace):
        interaction = client().interactions.create(
            model=config.MODEL,
            system_instruction=instruction,
            tools=tools,
            input=model_input,
            previous_interaction_id=previous_id,
        )
        log_values["status"] = interaction.status
        record(trace, interaction)
        log_values["tool_calls"] = len(function_calls(interaction))
    return interaction


def read_image(image_b64, mime_type, instruction, question, schema):
    """One request about one image (sent as in Week 4, Session 1, section 1), with the reply in `schema`.
    Not part of any conversation."""
    with (span("llm.read_image", model=config.MODEL, mime=mime_type) as log_values,
          tracing.observe("llm.read_image", "generation", model=config.MODEL) as trace):
        interaction = client().interactions.create(
            model=config.MODEL,
            system_instruction=instruction,
            input=[{"type": "image", "data": image_b64, "mime_type": mime_type},
                   {"type": "text", "text": question}],
            response_format={"type": "text", "mime_type": "application/json", "schema": schema},
        )
        log_values["status"] = interaction.status
        record(trace, interaction)
    return interaction


def write_json(text, instruction, schema):
    """One request about one text, with the reply as JSON in `schema` (structured output: Week 3, Session 1,
    section 5). Not part of any conversation."""
    with (span("llm.write_json", model=config.MODEL) as log_values,
          tracing.observe("llm.write_json", "generation", model=config.MODEL) as trace):
        interaction = client().interactions.create(
            model=config.MODEL,
            system_instruction=instruction,
            input=text,
            response_format={"type": "text", "mime_type": "application/json", "schema": schema},
        )
        log_values["status"] = interaction.status
        record(trace, interaction)
    return interaction


def record(trace, interaction):
    """What Langfuse gets about one call: the tokens, the status and how many tools it asked for. Never the text."""
    trace["usage_details"] = tracing.usage(interaction)
    trace["metadata"] = {"status": interaction.status, "tool_calls": len(function_calls(interaction))}


def function_calls(interaction):
    """The tools the model asks for. We look at the steps, never at the text: there can be text before a call.
    A reply that was cut short can have no steps at all (Week 6, Session 1, section 3)."""
    return [step for step in (interaction.steps or []) if step.type == "function_call"]
