# GarageDesk

A chat assistant for a (fictional) car repair shop, GarageDesk Demo Workshop.
Capstone Project, NOVA IMS 2026/27. Team GarageDesk.

Status: working prototype, run locally. A customer describes a problem or sends a
photo of a warning light, gets a service and a price, picks a free time and
books it with a Confirm button. The workshop confirms it on the admin page, and
the chat tells the customer.

## Run it

```bash
uv sync
cp .env.example .env      # then paste your GOOGLE_API_KEY, and set ADMIN_PASSWORD
cp data/demo_bookings.json data/bookings.json   # optional: start with example bookings
uv run streamlit run app.py
uv run pytest             # offline: no key needed
uv run python scripts/eval_doc_search.py   # how well document search finds the right section
```

## What works today

- The chat says it is an AI, under the title and in its first message:
  "You are chatting with an AI assistant. A person at the workshop confirms every booking." (EU AI Act, Article 50)
- Above Confirm, every booking card says what is stored and that it is deleted when the course ends,
  and asks not to enter real personal data (the free Gemini tier may use prompts). A real workshop
  would keep bookings 24 months after the visit, as long as the parts warranty (`docs/DATA.md`).
- Chat in Streamlit, with the conversation chained through the Interactions API.
- Agent loop with tools, stopped after `MAX_ROUNDS` rounds (config.py).
- Tools: `get_service_price`, `check_availability`, `find_booking` (read only), `book_slot`, `cancel_booking`.
- `find_booking` and `cancel_booking` need the reference **and** the phone the booking was made with,
  checked in code: references are easy to guess, so a reference alone shows no one's data. A wrong
  reference and a wrong phone get the same answer. Only a pending or confirmed booking can be cancelled,
  checked again when the customer presses Confirm.
- Free times: `check_availability` gives the five next days with free times, from the day the
  customer wants (or today). The assistant offers the first one; the chat shows the other four in a
  table under its answer, built from the tool's result, not written by the model.
- Scheduling rules in code: opening hours, open days, closed on Portuguese and Lisbon public
  holidays (`closed_days` in `data/shop.json`, listed in the FAQ too), no job over lunch, one
  mechanic and (if needed) one lift free for the whole job; of those free, the job goes to the one
  with the fewest booked hours that day, so the work is shared out.
- Booking and cancelling only happen when the user presses Confirm. The slot is
  checked again at that moment.
- Bookings saved to `data/bookings.json`, checked against the `Booking` record
  (`docs/DATA.md`). A new booking is `pending` until the admin confirms it.
  A phone number is required and checked (9 to 15 digits); it is stored in one form, so it can later be
  compared with the one the customer types to look up or cancel a booking.
- The car must be a make we know (56 makes in `data/cars.json`, short names like VW or Mercedes
  work) and a model; a model not in the list is accepted. Without a model, or with an unknown make,
  the assistant asks again (`garagedesk/cars.py`). The admin picks the make and model from lists
  that filter as you type.
- When a Gemini call fails, the chat says what to do in plain words instead of the raw error:
  429 wait a minute, 5xx try again, 404 start a new conversation (`garagedesk/errors.py`).
- A photo of a dashboard warning light can be attached in the chat. Gemini reads
  it once into a checked reading; the agent gets that reading, not the image.
- Admin page (test version, one password from `.env`): new requests with the most
  urgent first, Confirm / Refuse, upcoming jobs with Done / Did not come / Cancel,
  a booking taken by phone (the + Add booking button opens a form; only free times are offered, the same checks as the
  chat, confirmed at once),
  a Statistics tab (how full the next 14 working days are, hours per mechanic, services booked,
  no-shows, revenue: `garagedesk/stats.py`),
  the history by number plate or by phone (all of one customer's cars together), and every booking in a table.
- Questions about the shop (hours, payment, warranty, cancelling) are answered
  from `shop_docs/`: the agent calls `search_shop_docs`, which finds the best
  sections with BM25 search, and answers only from them (`docs/DOC_QA.md`).
- While the chat is open, it checks every 10 seconds whether the workshop has
  answered a booking made in it, and says so in the conversation. No SMS or
  e-mail yet.
- "Today" and the free times use the shop's time zone (`TIMEZONE`, default
  Europe/Lisbon), not the server clock (`garagedesk/clock.py`).
- Logging: every Gemini call, tool call and agent turn is one log line with its
  time in ms, without the customer's text or personal data (`garagedesk/logs.py`).
- GitHub Actions runs the tests and the document-search evaluation on every push.
- Deployment on Streamlit Community Cloud, secrets in the app settings (`docs/DEPLOY.md`).

## Not yet

The admin summary written by Gemini, a database instead of JSON (on Streamlit
Cloud the bookings file starts empty after each restart), Langfuse tracing (the
log already times each call).

## Files

| File | What it does |
|---|---|
| `app.py` | entry point: chooses the page (`st.navigation`) |
| `.streamlit/config.toml` | the look: one dark theme with an amber accent, the Inter font |
| `static/` | the logo and the Inter font files (served by the app itself, not loaded from Google: no visitor data goes to a font service); `static/fonts/OFL.txt` is the font's licence |
| `pages/chat.py` | the customer's chat, photo upload, the proposal card with Confirm / Cancel |
| `pages/admin.py` | the workshop's admin page |
| `config.py` | model, key, admin password, time zone, log level, file paths, round limit; `setting()` reads `.env` or Streamlit secrets |
| `garagedesk/agent.py` | the loop: message, tool calls, answer |
| `garagedesk/llm.py` | the only file that talks to Gemini |
| `garagedesk/tools.py` | tool registry and `run_tool()` |
| `garagedesk/schemas.py` | tool arguments, the `Booking` record and the photo reading (pydantic) |
| `garagedesk/prompts.py` | system instructions: the agent's and the photo reader's |
| `garagedesk/scheduling.py` | when a job can start |
| `garagedesk/photos.py` | reads a dashboard photo and checks the reading |
| `garagedesk/admin.py` | what the admin sees and the allowed status changes |
| `garagedesk/stats.py` | the admin's statistics: workload per day and mechanic, services, no-shows, revenue |
| `garagedesk/notify.py` | tells the chat when the workshop answers a booking |
| `garagedesk/cars.py` | car makes and models, and the check on the car a customer gives |
| `garagedesk/errors.py` | what the chat says when a Gemini call fails |
| `garagedesk/store.py` | reads and writes the JSON files |
| `garagedesk/clock.py` | the time in the shop's time zone |
| `garagedesk/logs.py` | log setup and timed spans |
| `garagedesk/docs_qa.py` | splits `shop_docs/` into sections and finds the ones that answer a question (BM25) |
| `data/shop.json` | services, prices, mechanics, lifts, hours, holidays |
| `data/cars.json` | car makes the workshop works on, their models, short names |
| `data/demo_bookings.json` | three example bookings for one car |
| `shop_docs/` | price list, FAQ, warranty, cancellation rules |
| `samples/warning_lights/` | drawn dashboard photos with their expected answers |
| `docs/DATA.md` | the booking record, statuses, documents, personal data |
| `docs/DEPLOY.md` | how the app is deployed, secrets, limits |
| `docs/DOC_QA.md` | how document questions work, and their evaluation |
| `eval/` | document-search questions and the latest results |
| `.github/workflows/tests.yml` | runs the tests on GitHub on every push |
| `docs/proposal/` | technical proposal (frontend and data part) and team handoff notes |
| `scripts/draw_warning_lights.py` | draws the sample warning-light images |
| `scripts/eval_doc_search.py` | evaluates document search (hit@1, hit@3, MRR) |
| `tests/` | 104 offline tests: scheduling, next free days, tools, look-up and cancel by phone, booking record, phone, documents, document search, photos, admin, admin page, notifications, API errors and AI notice, clock, logging, settings |

The tool registry and `run_tool()` follow the shape of the course's Week 5 `tools.py`.
