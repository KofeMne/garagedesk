"""The agent loop: send the message, run the tools the model asks for, repeat.

One call to reply() handles one customer message. It returns the answer, the id
to chain the next message on, what the tools did, and any proposal the user has
to confirm.
"""
import json

import config
from garagedesk import llm, prompts, store, tools


def reply(message, previous_id=None, note=""):
    """`note` is something the app tells the model, such as a button the customer pressed."""
    instruction = prompts.instruction(store.load_shop())
    tool_log, proposals = [], []

    text_in = f"<note>{note}</note>\n" if note else ""
    answer = llm.ask(text_in + f"<message>{message}</message>", previous_id, instruction, tools.DECLARATIONS)
    rounds = 0
    while llm.function_calls(answer):
        if rounds == config.MAX_ROUNDS:
            return "Sorry, I could not finish that. Could you say it again more simply?", answer.id, tool_log, proposals
        rounds += 1
        results = []
        for call in llm.function_calls(answer):
            result = tools.run_tool(call.name, call.arguments)
            tool_log.append(f"{call.name} {json.dumps(call.arguments)} -> {json.dumps(result)[:200]}")
            if result.get("needs_confirmation"):
                proposals.append(result["proposal"])
            results.append({"type": "function_result", "call_id": call.id, "name": call.name, "result": result})
        answer = llm.ask(results, answer.id, instruction, tools.DECLARATIONS)

    text = (answer.output_text or "").strip()
    if answer.status != "completed" or not text:
        text = "Sorry, something went wrong with that answer. Please try again."
    return text, answer.id, tool_log, proposals
