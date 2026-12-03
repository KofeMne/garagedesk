# Branch `worktree-booking-record`: what changed, and what each of us needs to do

*From Ekaterina, 3 December 2026. Please read it before merging.*

## What this branch adds

| Area | Change |
|---|---|
| Booking record | `Booking` in `schemas.py`, validated in `store.add_booking()`. New fields: `problem`, `urgency`, optional `plate` and `phone`, `price_eur` as quoted, `created_at`, `admin_summary`, `admin_note`. |
| Statuses | A new booking is `pending` until the admin confirms it (the proposal says the admin confirms). Flow: `pending → confirmed → done / missed`, and `cancelled` from either. |
| Shop data | 4 mechanics and 3 lifts (the proposal says three lifts). |
| Documents | `shop_docs/`: price list, FAQ, warranty, cancellation, in Markdown (~1,500 tokens in all). A test keeps prices and hours equal to `shop.json`. |
| Sample images | `samples/warning_lights/`: 8 drawn dashboard photos and `labels.json`, plus the script that draws them. |
| Photo upload | 📎 in the chat. `photos.py` reads the photo once (structured output), drops an invented service, and gives the agent a note instead of the image. |
| Admin page | `pages/admin.py` and `garagedesk/admin.py`: password login, requests, confirm or refuse, done or missed with a note, car history by plate. |
| Notifications | The chat checks every 10 s and tells the customer when the workshop answers (`notify.py`). |
| Structure | `app.py` is now only the `st.navigation` router; the chat moved to `pages/chat.py`. |
| Docs | `docs/DATA.md`. README updated. |
| Safety | `.gitignore` now ignores `.env*` except `.env.example`. An editor backup with a key (`.env.save`) was almost committed here; it was removed from this branch before any push. |
| Tests | 12 → 32 offline tests, no key needed. Includes AppTest tests of the admin page and the notification. |

## Vitalii (backend & AI): please review, I edited your files

**What I changed in your code:**
- `schemas.BookSlot` has new optional fields (`plate`, `phone`, `problem`, `urgency`).
- `tools.book_slot` passes them on.
- `prompts.instruction` says what to collect and what a `<note>` can carry (a click, a photo reading, a workshop answer).
- `prompts.photo_instruction` is new.
- `llm.read_image()` is new.
- The chat page moved to `pages/chat.py`.

**What needs changing in your part:**
1. **`cancel_booking` can cancel finished bookings.** It only refuses `cancelled`, so a `done` or `missed` booking can be "cancelled". Allow `pending` and `confirmed` only.
2. **`find_booking` shows personal data to anyone with a reference.** References are sequential (GD-0001, GD-0002…), so a customer can type the next one and see another customer's name and phone. This is a GDPR problem. Possible fixes: ask for the plate or the name as well and compare, or return no phone or name.
3. **`admin_summary` is not written yet.** The proposal says Gemini writes the admin's summary (car, problem, urgency). The field and the admin page are ready for it, and it could be filled when the booking is made.
4. **Moving a booking.** The proposal promises "move or cancel". Today `cancellation.md` says to book the new time, then cancel the old one. Either build a reschedule flow or keep that wording.
5. **API errors by `status_code`.** Today the page shows the raw exception (handbook ch. 2: 429 means wait, 5xx means retry later, 404 means start a new conversation). I will do the page side if `agent.reply` raises something I can tell apart.
6. **Evaluation set.** `samples/warning_lights/labels.json` is ready for the photo task. The agent needs its own set of 10 to 20 messages. Also decide the battery urgency: the label says `soon`, Gemini says `urgent`.

## Tymur (DevOps & document Q&A)

1. **Document Q&A:** `shop_docs/*.md`, in Markdown, one `##` per topic, about 20 sections, about 1,500 tokens in all. Format, size and the "one source of truth" rule are in `docs/DATA.md`.
2. **Hosted database:** chat and admin share bookings through `store.py`: `load_bookings`, `add_booking`, `find_booking`, `update_booking`, `cancel_booking`. Files are not kept on Streamlit Community Cloud, so the DB store needs the same functions. The reference is `len + 1` today; with a database it should be a counter (handbook ch. 10).
3. **Tracing:** two kinds of model call now need a generation span: `llm.ask` (agent) and `llm.read_image` (photo). Admin clicks and chat Confirm clicks are turns without a model call (handbook ch. 8).
4. **Secrets on the host:** `GOOGLE_API_KEY` and `ADMIN_PASSWORD` (new, also in `.env.example`).
5. **Time zone:** `prompts.py` and `scheduling.py` use the server's clock. On Streamlit Cloud that is probably UTC, while Lisbon is UTC+1 in summer. A `TIMEZONE` setting in `config.py` would fix it.
6. **Tests:** the AppTest tests take a few seconds on the first run. Everything runs offline with `uv run pytest`.

## Everyone

- Agree on **retention**: how long bookings are kept (I proposed 12 months) and how long traces are kept.
- Each of us must be able to explain this code at the defence. Please read `docs/DATA.md`, `garagedesk/admin.py`, `photos.py` and `notify.py`.
- The lift count (3) and the `pending` status now match the proposal. Use them in the architecture diagram.
