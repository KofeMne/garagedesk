"""The only file that talks to Gemini. Swapping the provider means changing this file."""
from google import genai

import config
from garagedesk.logs import span

_client = None


def client():
    global _client
    if _client is None:
        _client = genai.Client(api_key=config.API_KEY)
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


def function_calls(reply):
    return [step for step in (reply.steps or []) if step.type == "function_call"]
