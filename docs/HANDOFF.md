# Branch `ekaterina/safety-notices`: what changed, and what each of us needs to do

*From Ekaterina, 22 December 2026. Please read it before reviewing the pull request.*

This branch does plan items 1 and 5 of the technical proposal (the parts on the chat page) and the
page side of item 4, plus several things for the admin and the look of the app. 144 offline tests
pass (`uv run pytest`), 54 before.

## What the branch adds

| Area | Change |
|---|---|
| Look-up and cancel (item 1) | `find_booking` and `cancel_booking` need the reference **and** the phone the booking was made with. A wrong reference and a wrong phone get the same answer. Only `pending` or `confirmed` bookings can be cancelled, checked again at the Confirm click. |
| Phone | Required for every booking, 9 to 15 digits, stored in one form (`schemas.phone_key`). `schemas.same_phone` compares a typed phone with a stored one (the country code may be left out). |
| AI notice (item 5) | A line under the chat title and the assistant's first message: "You are chatting with an AI assistant. A person at the workshop confirms every booking." |
| Personal-data notice (item 5) | Above Confirm on every booking card: what is stored, that the demo deletes it when the course ends, and a request for invented data. |
| API errors (item 4, page side) | `garagedesk/errors.py` turns a Gemini error into a plain message: 429 wait, 5xx try again, 404 start a new conversation, other 4xx call the workshop. The raw exception is no longer shown; the log keeps its type and status. |
| Free times | `check_availability` returns the five next days with free times; its `day` is optional. The chat shows the first day in the answer and the next four in a table built from the tool's result. |
| Holidays | `closed_days` in `data/shop.json`: the Portuguese public holidays and Saint Anthony (Lisbon). The FAQ lists them; a test keeps the two equal. |
| Cars | `data/cars.json` (56 makes and their models) and `garagedesk/cars.py`. The chat needs a known make and a model; it offers the make's models, and guesses a mistyped make. |
| Mechanics | Of the free mechanics and lifts, a job goes to the one with the fewest booked hours that day. Before, Mechanic 1 got every job. |
| Double booking (bug) | At the Confirm click the chat now books the mechanic and lift free at that moment, not the ones free when the slot was proposed. |
| Admin | **+ Add booking** (a booking taken by phone, confirmed at once), history by phone, the phone in the All bookings table, a Statistics tab. |
| Look | `.streamlit/config.toml` (dark theme, amber accent), the Inter font and the logo in `static/`. |
| Retention | Decided: a real workshop keeps bookings 24 months after the visit, as long as the 2-year parts warranty. The demo deletes them when the course ends. `docs/DATA.md` |
| Removed | `docs/proposal/`: my draft of the proposal (the PDF we submitted replaces it) and the old handoff (replaced by this file). |

## Vitalii (backend & AI): please review, I edited your files

**What I changed in your code:**

- `tools.py`: `find_booking` and `cancel_booking` use `own_booking()` (reference + phone) and the
  `OPEN` statuses; `check_availability` returns `free_days`; the tool descriptions say so.
- `schemas.py`: `phone_key`, `same_phone`, the `Phone` and `Car` types; `BookSlot.phone` and
  `BookSlot.car` are checked; `FindBooking` and `CancelBooking` have a `phone`;
  `CheckAvailability.day` is optional.
- `prompts.py`: ask for the phone; ask for the reference and the phone to look up or cancel; use the
  car as the customer gave it and never add a model; offer the first free day, the table shows the
  rest.

**Still yours from the plan:**

1. **Retry** on 500 or 503 in `llm.py` (item 4). `errors.user_message()` already gives the message
   when the retries run out.
2. **Topic limit** in the prompt (item 5). The message limit per session is on the chat page: I can
   do it if you agree on the number.
3. **The admin summary** (item 6): `admin_summary` is shown on the admin card when it is filled.
4. **The agent evaluation** (item 7). Worth adding: a customer who gives only the make (the model
   used to invent "Dacia Sandero"), and a reference with a wrong phone.

## Tymur (DevOps & document Q&A)

**What changed in your area:**

- `store.add_booking(fields, status="pending")` takes a status: a booking the admin enters is
  `confirmed` at once. The MongoDB store needs the same argument.
- `shop_docs/faq.md` lists the holidays, so `eval/doc_search_results.md` was run again: hit@1 95%,
  hit@3 100%, as before.
- New files the deploy needs: `.streamlit/config.toml` (it sets `server.enableStaticServing`, which
  serves `static/`), `static/`, `data/cars.json`. Nothing new in the secrets.

**Worth knowing for the deploy:**

- Right after the server starts, if the first visitor opens `/admin` directly, Streamlit runs
  `pages/admin.py` without `app.py` (no theme fix, no logo, the menu shows file names). Once
  anyone has opened the main page, `/admin` works. Opening the main page first, as in the final
  checks on 2 January, avoids it.
- `data/bookings.json` stays out of git, as before.

## Everyone

- **Each year:** Good Friday and Corpus Christi move with Easter. `closed_days` has them for 2027
  only; add the next year's dates in December.
- **To explain at the defence:** `garagedesk/cars.py`, `garagedesk/stats.py`, `garagedesk/errors.py`
  and the new rule in `scheduling.pick_resources` (the least booked mechanic).
- Plan items still open: 2, 3, the retry in 4, the topic and message limits in 5, 6, 7, 8 and 9
  (saving a booking after Confirm still happens in `pages/chat.py`).
