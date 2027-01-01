"""GarageDesk. Run with:  uv run streamlit run app.py

The entry point only chooses the page: the customer's chat, or the workshop's
admin page. Each page is in pages/.
"""
import streamlit as st

from garagedesk import logs

logs.setup()

st.set_page_config(page_title="GarageDesk", page_icon=":material/handyman:", layout="wide")
st.logo("static/logo.svg", icon_image="static/icon.svg", size="large")
# The theme (.streamlit/config.toml) has no setting for the text on amber buttons; white on amber is hard
# to read, so it is dark here.
st.html("""<style>
[data-testid="stBaseButton-primary"]:not(:disabled),
[data-testid="stBaseButton-primary"]:not(:disabled) * { color: #131518 !important; }
[data-testid="stBaseButton-pillsActive"], [data-testid="stBaseButton-pillsActive"] * { color: #131518 !important; }
</style>""")

page = st.navigation([
    st.Page("pages/chat.py", title="Chat", icon=":material/chat:", default=True),
    st.Page("pages/admin.py", title="Admin", icon=":material/admin_panel_settings:"),
])
page.run()
