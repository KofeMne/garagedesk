# GarageDesk

A chat assistant for a (fictional) car repair shop, GarageDesk Demo Workshop.
Capstone Project, NOVA IMS 2026/27. Team GarageDesk.

Status: first working slice. A customer describes a problem, gets a service and
a price, picks a free time and books it with a Confirm button.

## Run it

```bash
uv sync
cp .env.example .env      # then paste your GOOGLE_API_KEY
uv run streamlit run app.py
uv run pytest             # the scheduling rules
```

## What works today

- Chat in Streamlit, with the conversation chained through the Interactions API.
- Agent loop with tools, stopped after `MAX_ROUNDS` rounds (config.py).
- Tools: `get_service_price`, `check_availability`, `find_booking` (read only), `book_slot`, `cancel_booking`.
- Scheduling rules in code: opening hours, open days, no job over lunch, one
  mechanic and (if needed) one lift free for the whole job.
- Booking and cancelling only happen when the user presses Confirm. The slot is
  checked again at that moment.
- Bookings saved to `data/bookings.json`.

## Not yet

Questions over the shop's documents, warning-light photos, admin page,
Langfuse tracing, database instead of JSON, deployment.

## Files

| File | What it does |
|---|---|
| `app.py` | Streamlit chat, the proposal card with Confirm / Cancel |
| `config.py` | model, key, file paths, round limit |
| `garagedesk/agent.py` | the loop: message, tool calls, answer |
| `garagedesk/llm.py` | the only file that talks to Gemini |
| `garagedesk/tools.py` | tool registry and `run_tool()` |
| `garagedesk/schemas.py` | tool arguments (pydantic) |
| `garagedesk/prompts.py` | system instruction |
| `garagedesk/scheduling.py` | when a job can start |
| `garagedesk/store.py` | reads and writes the JSON files |
| `data/shop.json` | services, prices, mechanics, lifts, hours |
| `tests/test_scheduling.py` | tests for the scheduling rules |
| `tests/test_tools.py` | tests for the tools |

The tool registry and `run_tool()` follow the shape of the course's Week 5 `tools.py`.
