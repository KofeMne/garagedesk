"""The customer's chat page. app.py opens it; run the app with:  uv run streamlit run app.py"""
from datetime import datetime

import pandas as pd
import streamlit as st

import config
from garagedesk import agent, bookings, errors, notify, photos, store

CHAT_KEYS = ("messages", "previous_id", "proposal", "note", "tool_log", "my_bookings", "summary_for")
CHECK_EVERY = "10s"  # how often the chat looks for the workshop's answer

# EU AI Act, Article 50: people must know they are talking to an AI. Shown under the title on every
# page load, and in the assistant's first message (proposal, section 5).
AI_NOTICE = "You are chatting with an AI assistant. A person at the workshop confirms every booking."
# Shown on every booking card, above Confirm: the moment the data is stored (docs/DATA.md, personal data).
DATA_NOTICE = ("We store your name, phone, car and the problem you described to handle this booking, "
               "and delete them when the course ends. This is a demo: please don't enter real personal data.")
GREETING = (f"Hello! {AI_NOTICE}\n\nDescribe the problem with your car, or attach a photo of a warning light, "
            "and I will suggest the service, its price and a free time. "
            "You can also ask about a booking you have, or about the workshop.\n\n"
            "This is a demo workshop: please use invented names and phone numbers.")

AVATAR = {"assistant": str(config.ROOT / "static" / "icon.svg"), "user": ":material/person:"}  # the amber logo: the assistant stands out

st.title("How can we help with your car?")
st.caption(store.load_shop()["name"])
st.markdown(f":primary-badge[:material/smart_toy: AI assistant] {AI_NOTICE}")

if not config.API_KEY:
    st.error("No API key found. Copy .env.example to .env and fill in GOOGLE_API_KEY.")
    st.stop()

if "messages" not in st.session_state:
    st.session_state.messages = [{"role": "assistant", "content": GREETING}]  # what the chat shows
    st.session_state.previous_id = None  # chains each message on the last answer
    st.session_state.proposal = None     # a booking or cancellation waiting for the user's click
    st.session_state.note = ""           # tells the model what the user clicked
    st.session_state.tool_log = []
    st.session_state.my_bookings = {}    # reference -> last status the customer saw
    st.session_state.summary_for = None  # a new booking that still needs its summary for the admin


def say(text, days=None):
    st.session_state.messages.append({"role": "assistant", "content": text, "days": days})


def other_free_days(tool_log):
    """The free days after the first one, from the last check_availability in this answer: the model
    offers the first day in its text, the table under it shows the rest. Built from the tool's result,
    so the table shows exactly what the code found free."""
    for entry in reversed(tool_log):
        if entry["tool"] == "check_availability":
            return [{"Day": datetime.fromisoformat(free_day["day"]).strftime("%a %d %b"),
                     "Free start times": ", ".join(free_day["free_starts"])}
                    for free_day in entry["result"].get("free_days", [])[1:]] or None
    return None


def confirm(proposal):
    """The user's click. garagedesk/bookings.py checks again and saves; the page shows what it answers."""
    if st.session_state.proposal is None:  # a second click on the same card: the first one did the work
        return
    st.session_state.proposal = None
    result = bookings.confirm(proposal)
    if result.status:
        st.session_state.my_bookings[result.reference] = result.status  # the customer knows already
    if result.status == "pending":
        st.session_state.summary_for = result.reference
    say(result.text)
    st.session_state.note = result.note


def decline():
    st.session_state.proposal = None
    result = bookings.decline()
    say(result.text)
    st.session_state.note = result.note


for shown_message in st.session_state.messages:
    with st.chat_message(shown_message["role"], avatar=AVATAR[shown_message["role"]]):
        if shown_message.get("image"):
            st.image(shown_message["image"], width=280)
        if shown_message["content"]:
            st.markdown(shown_message["content"])
        if shown_message.get("days"):
            st.caption("Other free days")
            st.table(pd.DataFrame(shown_message["days"]).set_index("Day"))  # a table wraps long rows of times

proposal = st.session_state.proposal
if proposal:
    with st.container(border=True):
        if proposal["action"] == "book":
            st.markdown(":material/event_available: **Booking request**")
            st.markdown(f"**{proposal['service_name']}** for {proposal['customer_name']} ({proposal['car']}), "
                        f"phone {proposal['phone']}  \n"
                        f"{proposal['start'].replace('T', ' ')} to {proposal['end'][-5:]}, {proposal['price_eur']} EUR")
            st.caption(f":material/lock: {DATA_NOTICE}")
        else:
            st.markdown(":material/event_busy: **Cancel booking**")
            st.markdown(f"Cancel booking **{proposal['reference']}** ({proposal['start'].replace('T', ' ')})?")
        left, right = st.columns(2)
        left.button("Confirm", type="primary", icon=":material/check:", on_click=confirm, args=(proposal,))
        right.button("Cancel", icon=":material/close:", on_click=decline)

@st.fragment(run_every=CHECK_EVERY if notify.watching(st.session_state.my_bookings) else None)
def workshop_answers():
    """Every few seconds: has the workshop answered a booking made in this chat?"""
    news = notify.changes(st.session_state.my_bookings)
    if not news:
        return
    for reference, status, text in news:
        st.session_state.my_bookings[reference] = status
        say(text)
    st.session_state.note = " ".join(filter(None, [st.session_state.note, notify.note_for_model(news)]))
    st.rerun()  # the whole page, so the news shows in the conversation


workshop_answers()

customer_input = st.chat_input("Describe the problem, or attach a photo of a warning light...",
                               accept_file=True, file_type=list(photos.MIME_TYPES), submit_mode="disable")
if customer_input:
    message = customer_input.text.strip()
    image_bytes, photo = None, None
    if customer_input.files:
        file = customer_input.files[0]
        image_bytes = file.getvalue()
        photo = (image_bytes, file.name)
    st.session_state.messages.append({"role": "user", "content": message, "image": image_bytes})
    try:
        with st.spinner("Thinking..."):
            answer_text, st.session_state.previous_id, tool_log, new_proposal = agent.reply(
                message, st.session_state.previous_id, st.session_state.note, photo)
        st.session_state.note = ""  # only now: if the call fails, the next message still carries it
        st.session_state.tool_log += tool_log
        if new_proposal:
            st.session_state.proposal = new_proposal
        say(answer_text, other_free_days(tool_log))
    except Exception as error:
        error_text, start_over = errors.user_message(error)
        if start_over:  # the conversation the model remembered is gone: the next message starts a new one
            st.session_state.previous_id = None
        say(error_text)
    st.rerun()

with st.sidebar:
    if st.button("New conversation", icon=":material/add_comment:", width="stretch"):
        for key in CHAT_KEYS:  # only the chat: an admin stays logged in
            st.session_state.pop(key, None)
        st.rerun()
    # For us and the demo: what the model asked the tools, and what they answered.
    with st.expander("Developer: what the tools did", icon=":material/terminal:"):
        st.caption(f"Model: `{config.MODEL}`")
        for entry in st.session_state.tool_log[-10:]:
            st.markdown(f"**{entry['tool']}**")
            st.json({"arguments": entry["arguments"], "result": entry["result"]}, expanded=False)

# Last, when the customer already sees their reference: the summary takes Gemini a second or more.
if st.session_state.summary_for:
    bookings.add_summary(st.session_state.summary_for)
    st.session_state.summary_for = None
