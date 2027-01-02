"""The agent loop: send the message, run the tools the model asks for, repeat.

One call to reply() handles one customer message. It returns the answer, the id
to chain the next message on, what the tools did, and the proposal the user has
to confirm (None if there is none).

The loop is the one from the course labs: Week 5, Session 1, section 3 (run_agent)
and, step by step, Week 6, Session 1. Ours also collects the proposal, because a web
page cannot stop and wait for a yes inside a tool.
"""
import config
from garagedesk import llm, photos, prompts, store, tools, tracing
from garagedesk.logs import log, span

# What the customer reads when the model gives no usable answer.
TOO_LONG = "Sorry, I could not finish that. Could you say it again more simply?"
NO_ANSWER = "Sorry, something went wrong with that answer. Please try again."
FAILED = (TOO_LONG, NO_ANSWER)

ONE_AT_A_TIME = ("Not prepared: the customer can confirm only one thing at a time, and a Confirm button for the other "
                 "one is already shown. Ask them to press it first, then to tell you to go on with this one.")


def reply(message, previous_id=None, note="", photo=None):
    """`note` is something the app tells the model, such as a button the customer pressed.
    `photo` is (the image's bytes, its file name), or None."""
    with (span("agent.reply", chars=len(message), note=bool(note), photo=bool(photo)) as log_values,
          tracing.observe("agent.reply", "agent") as trace):
        trace["metadata"] = {"chars": len(message), "note": bool(note), "photo": bool(photo)}
        if photo:
            image_bytes, filename = photo
            note = f"{note}\n{photo_note(image_bytes, filename)}".strip()
            message = message or "Here is a photo of my dashboard."
        answer_text, answer_id, tool_log, proposal = run_agent(message, previous_id, note)
        log_values["tool_calls"] = len(tool_log)
        log_values["tools"] = ",".join(entry["tool"] for entry in tool_log) or "none"
        trace["metadata"].update(tool_calls=len(tool_log), proposal=proposal is not None)
        if answer_text in FAILED:
            trace.update(level="WARNING", status_message="no usable answer")
    return answer_text, answer_id, tool_log, proposal


def photo_note(image_bytes, filename):
    """What the photo shows, as a line for the model (photos.py). A failed call to Gemini is not caught here."""
    try:
        reading = photos.read_warning_light(image_bytes, photos.mime_type(filename))
        return photos.note(reading)
    except ValueError:
        return "The customer sent a photo, but it could not be read. Ask them which light is lit."


def run_agent(message, previous_id, note):
    """The model asks, our code acts, the result goes back: until the model stops asking."""
    instruction = prompts.instruction(store.load_shop())
    tool_log = []    # what was done, whatever the answer says
    proposal = None
    rounds = 0

    # The customer's text goes inside tags, so that it is data and not instructions (Week 3, Session 1, section 2).
    model_input = f"<message>{message}</message>"
    if note:
        model_input = f"<note>{note}</note>\n{model_input}"
    interaction = llm.ask(model_input, previous_id, instruction, tools.DECLARATIONS)

    while True:
        calls = llm.function_calls(interaction)
        if not calls:
            break  # the model stopped asking: this is the answer
        if rounds == config.MAX_ROUNDS:
            log.warning("agent stopped after %s tool rounds", rounds)
            return TOO_LONG, interaction.id, tool_log, proposal
        rounds += 1

        results = []
        for call in calls:  # one after another, in the order given
            result = tools.run_tool(call.name, call.arguments)
            if result.get("needs_confirmation"):
                if proposal is None:
                    proposal = result["proposal"]
                else:  # the chat shows one card: a second one would replace the first without a word
                    result = {"error": ONE_AT_A_TIME}
            tool_log.append({"tool": call.name, "arguments": call.arguments, "result": result})
            results.append({"type": "function_result", "call_id": call.id, "name": call.name, "result": result})
        interaction = llm.ask(results, interaction.id, instruction, tools.DECLARATIONS)

    # A reply can be cut short, or come back empty (Week 6, Session 1, step 9): never show that as an answer.
    answer_text = (interaction.output_text or "").strip()
    if interaction.status != "completed" or not answer_text:
        log.warning("agent got no usable answer status=%s", interaction.status)
        answer_text = NO_ANSWER
    return answer_text, interaction.id, tool_log, proposal
