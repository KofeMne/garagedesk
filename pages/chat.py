"""The customer's chat page. app.py opens it; run the app with:  uv run streamlit run app.py"""
from datetime import datetime

import pandas as pd
import streamlit as st

import config
from garagedesk import agent, bookings, errors, notify, photos, store

CHAT_KEYS = ("messages", "previous_id", "proposal", "note", "tool_log", "my_bookings")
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


def say(text, days=None):
    st.session_state.messages.append({"role": "assistant", "content": text, "days": days})


def other_free_days(tool_log):
    """The free days after the first one, from the last check_availability in this answer: the model
    offers the first day in its text, the table under it shows the rest. Built from the tool's result,
    so the table shows exactly what the code found free."""
    for entry in reversed(tool_log):
        if entry["tool"] == "check_availability":
            return [{"Day": datetime.fromisoformat(d["day"]).strftime("%a %d %b"),
                     "Free start times": ", ".join(d["free_starts"])}
                    for d in entry["result"].get("free_days", [])[1:]] or None
    return None


def confirm(proposal):
    """The user's click. garagedesk/bookings.py checks again and saves; the page shows what it answers."""
    if st.session_state.proposal is None:  # a second click on the same card: the first one did the work
        return
    st.session_state.proposal = None
    result = bookings.confirm(proposal)
    if result.status:
        st.session_state.my_bookings[result.reference] = result.status  # the customer knows already
    say(result.text)
    st.session_state.note = result.note


def decline():
    st.session_state.proposal = None
    result = bookings.decline()
    say(result.text)
    st.session_state.note = result.note


for msg in st.session_state.messages:
    with st.chat_message(msg["role"], avatar=AVATAR[msg["role"]]):
        if msg.get("image"):
            st.image(msg["image"], width=280)
        if msg["content"]:
            st.markdown(msg["content"])
        if msg.get("days"):
            st.caption("Other free days")
            st.table(pd.DataFrame(msg["days"]).set_index("Day"))  # a table wraps long rows of times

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
    for ref, status, text in news:
        st.session_state.my_bookings[ref] = status
        say(text)
    st.session_state.note = " ".join(filter(None, [st.session_state.note, notify.note_for_model(news)]))
    st.rerun()  # the whole page, so the news shows in the conversation


workshop_answers()

sent = st.chat_input("Describe the problem, or attach a photo of a warning light...",
                     accept_file=True, file_type=list(photos.MIME_TYPES), submit_mode="disable")
if sent:
    prompt = sent.text.strip()
    photo = sent.files[0] if sent.files else None
    image = photo.getvalue() if photo else None
    st.session_state.messages.append({"role": "user", "content": prompt, "image": image})
    notes = [st.session_state.note] if st.session_state.note else []
    st.session_state.note = ""
    try:
        with st.spinner("Thinking..."):
            if photo:
                try:
                    reading = photos.read_warning_light(image, photos.mime_type(photo.name))
                    notes.append(photos.note(reading))
                except ValueError:
                    notes.append("The customer sent a photo, but it could not be read. Ask them which light is lit.")
            message = prompt or "Here is a photo of my dashboard."
            text, st.session_state.previous_id, log, proposals = agent.reply(
                message, st.session_state.previous_id, "\n".join(notes))
        st.session_state.tool_log += log
        if proposals:
            st.session_state.proposal = proposals[-1]
        say(text, other_free_days(log))
    except Exception as error:
        text, start_over = errors.user_message(error)
        if start_over:  # the conversation the model remembered is gone: the next message starts a new one
            st.session_state.previous_id = None
        say(text)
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
