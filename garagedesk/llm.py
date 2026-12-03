"""The only file that talks to Gemini. Swapping the provider means changing this file."""
from google import genai

import config

_client = None


def client():
    global _client
    if _client is None:
        _client = genai.Client(api_key=config.API_KEY)
    return _client


def ask(input, previous_id, instruction, tools):
    """One request to the Interactions API, chained on the previous one."""
    return client().interactions.create(
        model=config.MODEL,
        system_instruction=instruction,
        tools=tools,
        input=input,
        previous_interaction_id=previous_id,
    )


def function_calls(reply):
    return [step for step in (reply.steps or []) if step.type == "function_call"]
