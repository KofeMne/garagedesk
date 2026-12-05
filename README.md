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

- Chat in Streamlit, with the conversation chained through the Interactions API.
- Agent loop with tools, stopped after `MAX_ROUNDS` rounds (config.py).
- Tools: `get_service_price`, `check_availability`, `find_booking` (read only), `book_slot`, `cancel_booking`.
- Scheduling rules in code: opening hours, open days, no job over lunch, one
  mechanic and (if needed) one lift free for the whole job.
- Booking and cancelling only happen when the user presses Confirm. The slot is
  checked again at that moment.
- Bookings saved to `data/bookings.json`, checked against the `Booking` record
  (`docs/DATA.md`). A new booking is `pending` until the admin confirms it.
- A photo of a dashboard warning light can be attached in the chat. Gemini reads
  it once into a checked reading; the agent gets that reading, not the image.
- Admin page (test version, one password from `.env`): new requests with the most
  urgent first, Confirm / Refuse, upcoming jobs with Done / Did not come / Cancel,
  a car's history by number plate, and every booking in a table.
- Questions about the shop (hours, payment, warranty, cancelling) are answered
  from `shop_docs/`: the agent calls `search_shop_docs`, which finds the best
  sections with BM25 search, and answers only from them (`docs/DOC_QA.md`).
- While the chat is open, it checks every 10 seconds whether the workshop has
  answered a booking made in it, and says so in the conversation. No SMS or
  e-mail yet.

## Not yet

The admin summary
written by Gemini, Langfuse tracing, database instead of JSON, deployment.

## Files

| File | What it does |
|---|---|
| `app.py` | entry point: chooses the page (`st.navigation`) |
| `pages/chat.py` | the customer's chat, photo upload, the proposal card with Confirm / Cancel |
| `pages/admin.py` | the workshop's admin page |
| `config.py` | model, key, admin password, file paths, round limit |
| `garagedesk/agent.py` | the loop: message, tool calls, answer |
| `garagedesk/llm.py` | the only file that talks to Gemini |
| `garagedesk/tools.py` | tool registry and `run_tool()` |
| `garagedesk/schemas.py` | tool arguments, the `Booking` record and the photo reading (pydantic) |
| `garagedesk/prompts.py` | system instructions: the agent's and the photo reader's |
| `garagedesk/scheduling.py` | when a job can start |
| `garagedesk/photos.py` | reads a dashboard photo and checks the reading |
| `garagedesk/admin.py` | what the admin sees and the allowed status changes |
| `garagedesk/notify.py` | tells the chat when the workshop answers a booking |
| `garagedesk/store.py` | reads and writes the JSON files |
| `garagedesk/docs_qa.py` | splits `shop_docs/` into sections and finds the ones that answer a question (BM25) |
| `data/shop.json` | services, prices, mechanics, lifts, hours |
| `data/demo_bookings.json` | three example bookings for one car |
| `shop_docs/` | price list, FAQ, warranty, cancellation rules |
| `samples/warning_lights/` | drawn dashboard photos with their expected answers |
| `docs/DATA.md` | the booking record, statuses, documents, personal data |
| `docs/DOC_QA.md` | how document questions work, and their evaluation |
| `eval/` | document-search questions and the latest results |
| `.github/workflows/tests.yml` | runs the tests on GitHub on every push |
| `docs/proposal/` | technical proposal (frontend and data part) and team handoff notes |
| `scripts/draw_warning_lights.py` | draws the sample warning-light images |
| `scripts/eval_doc_search.py` | evaluates document search (hit@1, hit@3, MRR) |
| `tests/` | 41 offline tests: scheduling, tools, booking record, documents, document search, photos, admin, admin page, notifications |

The tool registry and `run_tool()` follow the shape of the course's Week 5 `tools.py`.
