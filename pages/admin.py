"""The workshop's admin page: new requests, upcoming jobs, history by plate or phone.

A test version: one shared password from .env (ADMIN_PASSWORD). The page only
shows what garagedesk/admin.py returns and passes the clicks to it.
"""
from datetime import datetime, time

import streamlit as st

from garagedesk import admin, clock, store

BADGE = {"urgent": ":red-badge[urgent]", "soon": ":orange-badge[soon]", "routine": ":gray-badge[routine]"}
STATUS = {"pending": ":blue-badge[pending]", "confirmed": ":green-badge[confirmed]", "done": ":gray-badge[done]",
          "cancelled": ":red-badge[cancelled]", "missed": ":orange-badge[missed]"}

st.title("Workshop admin")
st.caption(store.load_shop()["name"] + " · test version")

# --- log in ------------------------------------------------------------------

if not admin.password_set():
    st.warning("The admin page is closed: set ADMIN_PASSWORD in .env and restart the app.")
    st.stop()

if not st.session_state.get("admin_ok"):
    with st.form("login"):
        password = st.text_input("Password", type="password")
        if st.form_submit_button("Log in", type="primary"):
            if admin.password_ok(password):
                st.session_state.admin_ok = True
                st.rerun()
            st.error("Wrong password.")
    st.stop()


# --- clicks ------------------------------------------------------------------

def change(reference, status, note_key=None):
    note = st.session_state.get(note_key) if note_key else None
    st.session_state.admin_message = admin.change_status(reference, status, note)


NEW = ("nb_name", "nb_phone", "nb_car", "nb_plate", "nb_problem")  # the customer fields of "Add booking"


def add_by_phone():
    """The Add booking button: admin.add_booking() checks and saves it; on success the form is emptied."""
    s = st.session_state
    if not s.get("nb_time"):
        s.admin_message = "Choose a free time first."
        return
    booking, s.admin_message = admin.add_booking(
        service=s.nb_service, start=datetime.combine(s.nb_day, time.fromisoformat(s.nb_time)),
        customer_name=s.nb_name.strip(), phone=s.nb_phone, car=s.nb_car.strip(),
        plate=s.nb_plate.strip() or None, problem=s.nb_problem.strip() or None, urgency=s.nb_urgency or "routine")
    if booking:
        for key in NEW:
            s[key] = ""


if message := st.session_state.pop("admin_message", None):
    st.toast(message)

with st.sidebar:
    if st.button("Log out"):
        st.session_state.admin_ok = False
        st.rerun()


# --- one booking -------------------------------------------------------------

def card(b, actions=True):
    start = datetime.fromisoformat(b["start"])
    with st.container(border=True):
        st.markdown(f"**{b['reference']}** {STATUS.get(b['status'], b['status'])} "
                    f"{BADGE.get(b.get('urgency'), '')} · **{start:%a %d %b, %H:%M}**–{b['end'][-5:]}")
        lift = f", {b['lift']}" if b.get("lift") else ""
        st.markdown(f"{b.get('service_name', b['service'])} · {b.get('price_eur', '?')} EUR · {b['mechanic']}{lift}")
        st.markdown(f"{b['customer_name']} · {b.get('phone') or 'no phone'} · "
                    f"{b['car']} {('· ' + b['plate']) if b.get('plate') else ''}")
        if b.get("problem"):
            st.text(f"“{b['problem']}”")  # the customer's words, shown as plain text
        if b.get("admin_summary"):
            st.caption(f"Summary: {b['admin_summary']}")
        if b.get("admin_note"):
            st.caption(f"Note: {b['admin_note']}")
        if not actions:
            return
        ref = b["reference"]
        if b["status"] == "pending":
            left, right, _ = st.columns([1, 1, 4])
            left.button("Confirm", key=f"ok_{ref}", type="primary", on_click=change, args=(ref, "confirmed"))
            right.button("Refuse", key=f"no_{ref}", on_click=change, args=(ref, "cancelled"))
        elif b["status"] == "confirmed":
            st.text_input("Note after the visit", key=f"note_{ref}", placeholder="e.g. Pads replaced, discs OK.")
            done, missed, cancel, _ = st.columns([1, 1, 1, 3])
            done.button("Done", key=f"done_{ref}", type="primary", on_click=change, args=(ref, "done", f"note_{ref}"))
            missed.button("Did not come", key=f"missed_{ref}", on_click=change, args=(ref, "missed", f"note_{ref}"))
            cancel.button("Cancel", key=f"cancel_{ref}", on_click=change, args=(ref, "cancelled", f"note_{ref}"))


# --- the page ----------------------------------------------------------------

counts = admin.counts()
a, b, c = st.columns(3)
a.metric("New requests", counts["pending"])
b.metric("Urgent, open", counts["urgent"])
c.metric("Jobs today", counts["today"])

new_tab, upcoming_tab, add_tab, history_tab, all_tab = st.tabs(
    [f"New requests ({counts['pending']})", "Upcoming", "Add booking", "History", "All bookings"])

with new_tab:
    for booking in admin.requests() or []:
        card(booking)
    if not admin.requests():
        st.info("No new requests.")

with upcoming_tab:
    for booking in admin.upcoming():
        card(booking)
    if not admin.upcoming():
        st.info("No confirmed jobs.")

with add_tab:
    st.caption("A booking taken by phone or at the desk. It is confirmed at once; "
               "the same rules as the chat choose a free mechanic and lift.")
    services = {s["id"]: s for s in store.load_shop()["services"]}
    left, right = st.columns(2)
    service_id = left.selectbox("Service", list(services), key="nb_service",
                                format_func=lambda i: f"{services[i]['name']} · {services[i]['price_eur']} EUR · "
                                                      f"{services[i]['minutes']} min")
    day = right.date_input("Day", min_value=clock.today(), key="nb_day", format="DD/MM/YYYY")
    times = [t.strftime("%H:%M") for t in admin.free_times(service_id, day)]
    if times:
        st.pills("Free start time", times, key="nb_time")
    else:
        st.info("Nothing free that day (closed, a holiday, full or already past). Choose another day.")
    left, right = st.columns(2)
    left.text_input("Customer's name", key="nb_name")
    right.text_input("Phone", key="nb_phone", placeholder="+351 912 345 678")
    left.text_input("Car (make and model)", key="nb_car", placeholder="e.g. Dacia Sandero")
    right.text_input("Number plate (optional)", key="nb_plate")
    st.text_input("Problem, in the customer's words (optional)", key="nb_problem")
    st.segmented_control("Urgency", ["routine", "soon", "urgent"], key="nb_urgency", default="routine")
    st.button("Add booking", type="primary", on_click=add_by_phone, disabled=not times)

with history_tab:
    by = st.radio("Find by", ["Number plate", "Phone"], horizontal=True,
                  help="By phone you see every car of one customer together.")
    if by == "Number plate":
        plate = st.selectbox("Car (number plate)", admin.plates(), index=None, placeholder="Choose a plate")
        if plate:
            visits = admin.history(plate)
            st.markdown(f"**{visits[-1]['car']} · {plate}** · {len(visits)} visit(s)")
            for booking in visits:
                card(booking, actions=False)
    else:
        phone = st.text_input("Customer's phone", placeholder="e.g. +351 912 345 678, or without +351")
        if phone.strip():
            visits = admin.customer_history(phone)
            if not visits:
                st.info("No bookings with this phone. Type at least 9 digits.")
            else:
                cars = sorted({b["car"] + (f" · {b['plate']}" if b.get("plate") else "") for b in visits})
                st.markdown(f"**{visits[-1]['customer_name']}** · {len(visits)} visit(s) · "
                            f"{len(cars)} car(s): {', '.join(cars)}")
                for booking in visits:
                    card(booking, actions=False)

with all_tab:
    columns = ("reference", "status", "urgency", "start", "service", "customer_name", "phone", "car", "plate", "mechanic", "lift")
    rows = [{k: b.get(k) for k in columns} for b in sorted(store.load_bookings(), key=lambda b: b["start"])]
    st.dataframe(rows, hide_index=True, use_container_width=True)
