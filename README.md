# GarageDesk

A chat assistant for a (fictional) car repair shop, GarageDesk Demo Workshop.
Capstone Project, NOVA IMS 2026/27. Team GarageDesk.

A customer describes a problem or sends a photo of a warning light, gets a service with its price,
sees the free times and books one with a Confirm button. The workshop confirms the booking on the
admin page, and the chat tells the customer. The workshop can also take bookings by phone, see a
customer's history and plan the week from its statistics.

Status: working prototype, deployed on Streamlit Community Cloud (`docs/DEPLOY.md`).

## Run it

```bash
uv sync
cp .env.example .env      # then paste your GOOGLE_API_KEY, and set ADMIN_PASSWORD
cp data/demo_bookings.json data/bookings.json   # optional: start with example bookings
uv run streamlit run app.py
uv run pytest             # 195 offline tests: no key needed
uv run python scripts/eval_doc_search.py   # how well document search finds the right section
uv run python scripts/eval_agent.py        # 30 scripted conversations with the real model: needs the key, uses its quota
```

## What works today

### The customer's chat (`pages/chat.py`)

- The chat says it is an AI, under the title and in its first message: "You are chatting with an AI
  assistant. A person at the workshop confirms every booking." (EU AI Act, Article 50).
- Gemini, through the Interactions API, with the conversation chained from message to message. The
  agent calls tools and stops after `MAX_ROUNDS` rounds (`config.py`).
- Free times: the assistant offers the first free day; a table under its answer shows the next four,
  built from the tool's result, not written by the model.
- Booking and cancelling only happen when the customer presses Confirm. The card above Confirm says
  what is stored, that the demo deletes it when the course ends, and asks not to enter real personal
  data (the free Gemini tier may use prompts).
- A photo of a dashboard warning light, or of damage to the car, can be attached. Gemini reads it once into
  a checked reading; the agent gets that reading, not the image.
- If the car may not be safe to drive (a crash, brakes that do not work), the assistant says so first: do not
  drive it, have it towed. It offers no service or price for crash damage, because the workshop has none.
- Questions about the shop (hours, payment, warranty, cancelling) are answered only from
  `shop_docs/`: the agent calls `search_shop_docs`, which finds the best sections with BM25 search
  (`docs/DOC_QA.md`).
- While the chat is open, it checks every 10 seconds whether the workshop has answered a booking made
  in it, and says so in the conversation. No SMS or e-mail.
- A Gemini call that fails with a 5xx is sent again, up to `API_ATTEMPTS` times in all. When it still
  fails, the chat says what to do instead of showing the raw error: 429 wait a minute, 5xx try again,
  404 start a new conversation (`garagedesk/errors.py`). A call without an answer fails after
  `API_TIMEOUT` seconds.
- The assistant only helps with the workshop: it refuses other topics, and does not reveal its
  instructions (`garagedesk/prompts.py`). `eval/agent_results.md` shows how well that holds.

### Bookings and their rules

- Tools: `get_service_price`, `check_availability`, `book_slot`, `find_booking`, `cancel_booking`,
  `search_shop_docs` (`garagedesk/tools.py`, described in `docs/TOOLS.md`). The model suggests; the
  code checks and decides.
- `check_availability` gives the five next days with free times, from the day the customer wants
  (or today).
- Only a time the app would offer can be booked: not a past one, and only on the half hour.
- Scheduling (`garagedesk/scheduling.py`): opening hours and open days; closed on Portuguese and
  Lisbon public holidays (`closed_days` in `data/shop.json`, listed in the FAQ too); no job over
  lunch; one mechanic and, if the service needs one, one lift free for the whole job. Of those free,
  the job goes to the one with the fewest booked hours that day, so the work is shared out.
- The slot is checked again when the customer presses Confirm, and the mechanic and lift free at that
  moment are booked. The check and the save happen under one lock, so two customers who click together do
  not get the same slot. This happens in `garagedesk/bookings.py`, not in the page.
- A phone number is required and checked (9 to 15 digits). `find_booking` and `cancel_booking` need
  the reference **and** that phone: references are easy to guess, so a reference alone shows no one's
  data, and a wrong reference and a wrong phone get the same answer. Only a pending or confirmed
  booking can be cancelled.
- The car must be a make we know (56 makes in `data/cars.json`; VW, Mercedes and the like work) and a
  model; a model not in the list is accepted. Without a model the assistant offers the make's models;
  for a mistyped make it asks "did you mean...?" (`garagedesk/cars.py`).
- Bookings are saved to `data/bookings.json`, checked against the `Booking` record (`docs/DATA.md`).
  One from the chat is `pending` until the admin confirms it.

### The workshop's admin page (`pages/admin.py`)

One shared password (`ADMIN_PASSWORD`). The page shows what `garagedesk/admin.py` returns and passes
the clicks to it.

- New requests, the most urgent first: Confirm or Refuse. Each request from the chat has a one-line
  summary written by Gemini, which does not get the customer's name, phone or plate for it.
- Upcoming jobs: Done, Did not come or Cancel, with a note after the visit.
- **+ Add booking** opens a form for a booking taken by phone: only free times are offered, the make
  and model come from lists that filter as you type, the same checks as the chat run, and the
  booking is confirmed at once.
- History by number plate, or by phone (all of one customer's cars together); every booking in a
  table.
- Statistics: how full the next 14 working days are, booked hours per mechanic, which services are
  booked, no-shows and revenue (`garagedesk/stats.py`).

### Underneath

- One dark theme with an amber accent and the Inter font (`.streamlit/config.toml`). The font files
  are in `static/`, served by the app, so no visitor's browser asks Google Fonts for them.
- "Today" and the free times use the shop's time zone (`TIMEZONE`, default Europe/Lisbon), not the
  server clock (`garagedesk/clock.py`).
- Logging: every Gemini call, tool call and agent turn is one log line with its time in ms, without
  the customer's text or personal data (`garagedesk/logs.py`).
- GitHub Actions runs the tests and the document-search evaluation on every push.

## Personal data

A booking holds a name, a phone, the car, an optional plate and the problem. All data in this
repository is invented. The demo deletes bookings when the course ends; a real workshop would keep
them 24 months after the visit, as long as the parts warranty. Details in `docs/DATA.md`.

## Not yet

From the plan in the technical proposal:

- A hosted database instead of the JSON file (on Streamlit Cloud the bookings file starts empty after
  each restart), with references from a counter.
- Langfuse tracing (the log already times each call).
- A limit on messages per session.
- The evaluation with the sample photos.
- `docs/ARCHITECTURE.md`.

## Files

| File | What it does |
|---|---|
| `app.py` | entry point: theme touches, logo, chooses the page (`st.navigation`) |
| `pages/chat.py` | the customer's chat, photo upload, the Confirm card, the free-days table |
| `pages/admin.py` | the workshop's admin page: requests, jobs, Add booking, history, statistics |
| `config.py` | model, key, admin password, time zone, log level, file paths, round limit; `setting()` reads `.env` or Streamlit secrets |
| `garagedesk/agent.py` | one customer message: reads the photo if there is one, then the loop of tool calls and the answer |
| `garagedesk/llm.py` | the only file that talks to Gemini |
| `garagedesk/tools.py` | tool registry and `run_tool()` |
| `garagedesk/bookings.py` | what the customer's Confirm click does: checks again, then saves or cancels |
| `garagedesk/summary.py` | the one-line summary of a new booking for the admin, written by Gemini |
| `garagedesk/schemas.py` | tool arguments, the `Booking` record, the photo reading, the phone check (pydantic) |
| `garagedesk/prompts.py` | system instructions: the agent's and the photo reader's |
| `garagedesk/scheduling.py` | when a job can start, and which mechanic and lift it gets |
| `garagedesk/cars.py` | car makes and models, and the check on the car a customer gives |
| `garagedesk/photos.py` | reads a photo (a warning light, or damage to the car) and checks the reading |
| `garagedesk/admin.py` | what the admin sees and does: status changes, history, bookings by phone |
| `garagedesk/stats.py` | the admin's statistics: workload per day and mechanic, services, no-shows, revenue |
| `garagedesk/notify.py` | tells the chat when the workshop answers a booking |
| `garagedesk/errors.py` | what the chat says when a Gemini call fails |
| `garagedesk/store.py` | reads and writes the JSON files |
| `garagedesk/clock.py` | the time in the shop's time zone |
| `garagedesk/logs.py` | log setup and timed spans |
| `garagedesk/tracing.py` | Langfuse: one trace per answer, without texts or personal data; optional |
| `garagedesk/docs_qa.py` | splits `shop_docs/` into sections and finds the ones that answer a question (BM25) |
| `data/shop.json` | services, prices, mechanics, lifts, hours, holidays |
| `data/cars.json` | car makes the workshop works on, their models, short names |
| `data/demo_bookings.json` | three example bookings for one car |
| `shop_docs/` | price list, FAQ, warranty, cancellation rules |
| `samples/warning_lights/` | drawn dashboard photos with their expected answers |
| `.streamlit/config.toml` | the theme: colours, radius, the Inter font |
| `static/` | the logo and the Inter font files; `static/fonts/OFL.txt` is the font's licence |
| `docs/DATA.md` | the booking record, statuses, documents, personal data |
| `docs/DEPLOY.md` | how the app is deployed, secrets, limits |
| `docs/TOOLS.md` | each tool: purpose, parameters, what it returns, how it fails |
| `docs/DOC_QA.md` | how document questions work, and their evaluation |
| `docs/HANDOFF.md` | what the latest branch changed, and what each of us needs to do |
| `eval/` | document-search questions and scripted conversations, with the latest results of both |
| `.github/workflows/tests.yml` | runs the tests on GitHub on every push |
| `scripts/draw_warning_lights.py` | draws the sample warning-light images |
| `scripts/eval_doc_search.py` | evaluates document search (hit@1, hit@3, MRR) |
| `scripts/eval_agent.py` | evaluates the agent in the conversations of `eval/conversations.json` |
| `tests/` | 195 offline tests: scheduling, tools, agent loop, booking record, phone, cars, Confirm click, chat, admin page, statistics, documents, document search, photos, notifications, errors, retries, clock, logging, settings |

The tool registry and `run_tool()` follow the shape of the course's Week 5 `tools.py`.
