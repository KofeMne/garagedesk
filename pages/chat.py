"""The customer's chat page. app.py opens it; run the app with:  uv run streamlit run app.py"""
from datetime import datetime

import streamlit as st

import config
from garagedesk import agent, notify, photos, scheduling, store

CHAT_KEYS = ("messages", "previous_id", "proposal", "note", "tool_log", "my_bookings")
CHECK_EVERY = "10s"  # how often the chat looks for the workshop's answer

st.title("GarageDesk")
st.caption(store.load_shop()["name"])

if not config.API_KEY:
    st.error("No API key found. Copy .env.example to .env and fill in GOOGLE_API_KEY.")
    st.stop()

if "messages" not in st.session_state:
    st.session_state.messages = []      # what the chat shows
    st.session_state.previous_id = None  # chains each message on the last answer
    st.session_state.proposal = None     # a booking or cancellation waiting for the user's click
    st.session_state.note = ""           # tells the model what the user clicked
    st.session_state.tool_log = []
    st.session_state.my_bookings = {}    # reference -> last status the customer saw


def say(text):
    st.session_state.messages.append({"role": "assistant", "content": text})


def confirm(proposal):
    """The user's click. Only here is a booking written or cancelled."""
    if proposal["action"] == "cancel":
        store.cancel_booking(proposal["reference"])
        st.session_state.my_bookings[proposal["reference"]] = "cancelled"  # the customer knows already
        say(f"Booking {proposal['reference']} is cancelled.")
        st.session_state.note = f"The customer confirmed: booking {proposal['reference']} was cancelled."
    else:
        # Check again: the slot may have been taken since the model proposed it.
        start = datetime.fromisoformat(proposal["start"])
        service = store.find_service(proposal["service"])
        if scheduling.pick_resources(store.load_shop(), start, service["minutes"],
                                     service["needs_lift"], store.load_bookings()) is None:
            say("Sorry, that time was just taken. Please ask for another time.")
            st.session_state.note = "The customer pressed Confirm but the slot was taken. Offer other times."
        else:
            booking = store.add_booking(proposal)
            st.session_state.my_bookings[booking["reference"]] = "pending"
            say(f"Request sent! Your reference is **{booking['reference']}**: {proposal['service_name']}, "
                f"{start:%A %d %B at %H:%M}, {proposal['price_eur']} EUR. The workshop will confirm it shortly.")
            st.session_state.note = (f"The customer confirmed: booking {booking['reference']} was made "
                                     "and is pending until the workshop confirms it.")
    st.session_state.proposal = None


def decline():
    say("OK, nothing was changed.")
    st.session_state.note = "The customer pressed Cancel on the proposal. Nothing was changed."
    st.session_state.proposal = None


for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        if msg.get("image"):
            st.image(msg["image"], width=280)
        if msg["content"]:
            st.markdown(msg["content"])

proposal = st.session_state.proposal
if proposal:
    with st.container(border=True):
        if proposal["action"] == "book":
            st.markdown(f"**{proposal['service_name']}** for {proposal['customer_name']} ({proposal['car']})  \n"
                        f"{proposal['start'].replace('T', ' ')} to {proposal['end'][-5:]}, {proposal['price_eur']} EUR")
        else:
            st.markdown(f"Cancel booking **{proposal['reference']}** ({proposal['start'].replace('T', ' ')})?")
        left, right = st.columns(2)
        left.button("Confirm", type="primary", on_click=confirm, args=(proposal,))
        right.button("Cancel", on_click=decline)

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
        say(text)
    except Exception as e:
        say(f"The API call failed: {type(e).__name__}. {str(e)[:200]}")
    st.rerun()

with st.sidebar:
    st.subheader("What the tools did")
    for entry in st.session_state.tool_log[-10:]:
        with st.expander(entry["tool"]):
            st.json({"arguments": entry["arguments"], "result": entry["result"]})
    st.divider()
    st.caption(f"Model: `{config.MODEL}`")
    if st.button("New conversation"):
        for key in CHAT_KEYS:  # only the chat: an admin stays logged in
            st.session_state.pop(key, None)
        st.rerun()
