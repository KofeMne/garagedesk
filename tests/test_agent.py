"""The agent loop, with a scripted model instead of Gemini. Run with:  uv run pytest"""
from types import SimpleNamespace

import pytest

import config
from garagedesk import agent, llm, photos, tools


def call(name, **arguments):
    return SimpleNamespace(type="function_call", id=f"call-{name}", name=name, arguments=arguments)


def says(text, status="completed"):
    return {"steps": [], "output_text": text, "status": status}


def asks_for(*calls):
    return {"steps": list(calls), "output_text": "", "status": "requires_action"}


@pytest.fixture
def model(monkeypatch):
    """model(answer, answer, ...) scripts the model. Returns the list of what it was sent: (input, previous id)."""
    def script(*answers):
        sent = []

        def ask(input, previous_id, instruction, declarations):
            sent.append((input, previous_id))
            answer = answers[min(len(sent), len(answers)) - 1]      # the last one repeats
            return SimpleNamespace(id=f"r{len(sent)}", **answer)

        monkeypatch.setattr(llm, "ask", ask)
        return sent
    return script


def test_the_tool_result_goes_back_and_the_conversation_is_chained(model):
    sent = model(asks_for(call("get_service_price", service="aircon")), says("It costs 70 EUR."))
    text, answer_id, tool_log, proposal = agent.reply("How much is it?", "r0")
    assert (text, answer_id, proposal) == ("It costs 70 EUR.", "r2", None)
    assert [previous_id for _, previous_id in sent] == ["r0", "r1"]
    [result] = sent[1][0]
    assert result["call_id"] == "call-get_service_price" and result["result"]["service"]["price_eur"] == 70
    assert [entry["tool"] for entry in tool_log] == ["get_service_price"]


def test_a_note_goes_in_front_of_the_message(model):
    sent = model(says("Hello."))
    agent.reply("Hi", note="The customer pressed Cancel.")
    assert sent[0][0] == "<note>The customer pressed Cancel.</note>\n<message>Hi</message>"


def test_the_loop_stops_after_max_rounds(model):
    sent = model(asks_for(call("get_service_price")))               # asks for a tool every time
    text, *_ = agent.reply("Hi")
    assert text == agent.TOO_LONG
    assert len(sent) == config.MAX_ROUNDS + 1


@pytest.mark.parametrize("answer", [says(""), says("Your car", status="incomplete")])
def test_an_answer_that_is_empty_or_cut_is_not_shown(model, answer):
    model(answer)
    text, *_ = agent.reply("Hi")
    assert text == agent.NO_ANSWER


def test_only_one_card_at_a_time(model, monkeypatch):
    """Moving a booking: a new one and a cancellation in one answer. The second would hide the first."""
    def run_tool(name, arguments):
        return {"needs_confirmation": True, "proposal": {"action": name}}

    monkeypatch.setattr(tools, "run_tool", run_tool)
    sent = model(asks_for(call("book_slot"), call("cancel_booking")), says("Press Confirm."))
    *_, proposal = agent.reply("Move my booking")
    assert proposal == {"action": "book_slot"}
    first, second = sent[1][0]
    assert "proposal" in first["result"] and "one thing at a time" in second["result"]["error"]


def test_a_photo_reaches_the_model_as_a_note(model, monkeypatch):
    reading = photos.WarningLightReading(is_dashboard=True, light="oil pressure", color="red", service="oil_change")
    monkeypatch.setattr(photos, "read_warning_light", lambda data, mime: reading)
    sent = model(says("That is the oil light."))
    agent.reply("", photo=(b"image", "dash.png"))
    assert "'oil pressure' light is lit" in sent[0][0] and "photo of my dashboard" in sent[0][0]


def test_a_photo_that_cannot_be_read_is_not_an_error(model):
    sent = model(says("Which light is lit?"))
    agent.reply("Look", photo=(b"text", "notes.txt"))               # refused before any call to Gemini
    assert "could not be read" in sent[0][0]
