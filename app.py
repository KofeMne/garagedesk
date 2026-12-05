"""GarageDesk. Run with:  uv run streamlit run app.py

The entry point only chooses the page: the customer's chat, or the workshop's
admin page. Each page is in pages/.
"""
import streamlit as st

from garagedesk import logs

logs.setup()

st.set_page_config(page_title="GarageDesk", page_icon=":wrench:", layout="wide")

page = st.navigation([
    st.Page("pages/chat.py", title="Chat", icon=":material/chat:", default=True),
    st.Page("pages/admin.py", title="Admin", icon=":material/admin_panel_settings:"),
])
page.run()
