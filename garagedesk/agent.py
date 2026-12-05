"""The agent loop: send the message, run the tools the model asks for, repeat.

One call to reply() handles one customer message. It returns the answer, the id
to chain the next message on, what the tools did, and any proposal the user has
to confirm.
"""
import config
from garagedesk import llm, prompts, store, tools
from garagedesk.logs import log, span


def reply(message, previous_id=None, note=""):
    """`note` is something the app tells the model, such as a button the customer pressed."""
    with span("agent.reply", chars=len(message), note=bool(note)) as info:
        text, answer_id, tool_log, proposals = _reply(message, previous_id, note)
        info["tool_calls"] = len(tool_log)
        info["tools"] = ",".join(t["tool"] for t in tool_log) or "none"
    return text, answer_id, tool_log, proposals


def _reply(message, previous_id, note):
    instruction = prompts.instruction(store.load_shop())
    tool_log, proposals = [], []

    text_in = f"<note>{note}</note>\n" if note else ""
    answer = llm.ask(text_in + f"<message>{message}</message>", previous_id, instruction, tools.DECLARATIONS)
    rounds = 0
    while llm.function_calls(answer):
        if rounds == config.MAX_ROUNDS:
            log.warning("agent stopped after %s tool rounds", rounds)
            return "Sorry, I could not finish that. Could you say it again more simply?", answer.id, tool_log, proposals
        rounds += 1
        results = []
        for call in llm.function_calls(answer):
            result = tools.run_tool(call.name, call.arguments)
            tool_log.append({"tool": call.name, "arguments": call.arguments, "result": result})
            if result.get("needs_confirmation"):
                proposals.append(result["proposal"])
            results.append({"type": "function_result", "call_id": call.id, "name": call.name, "result": result})
        answer = llm.ask(results, answer.id, instruction, tools.DECLARATIONS)

    text = (answer.output_text or "").strip()
    if answer.status != "completed" or not text:
        log.warning("agent got no usable answer status=%s", answer.status)
        text = "Sorry, something went wrong with that answer. Please try again."
    return text, answer.id, tool_log, proposals
