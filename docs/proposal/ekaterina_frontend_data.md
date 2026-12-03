# Technical Proposal: Frontend & Data

*GarageDesk, NOVA IMS Capstone 2026/27. Part written by Ekaterina Selikhovkina (20231788).*

## 1. Role and responsibilities

**Ekaterina Selikhovkina: Frontend & data.** I own:

- **The interface:** the Streamlit app, which has two pages. The customer's chat covers messages, photo upload, the Confirm card and notifications. The workshop's admin page covers requests, status changes and car history.
- **The data of the fictional workshop:** `data/shop.json` (services, prices, durations, mechanics, lifts, hours), the booking record and its statuses, and the demo bookings.
- **The shop's documents:** the price list, FAQ, warranty and cancellation rules that the document Q&A answers from (`shop_docs/`).
- **The sample images:** the warning-light photos and their expected answers, used for development, the demo and the evaluation set.
- **Compliance on screen:** the notice that the customer is talking to an AI (EU AI Act, Art. 50) and the personal-data notice (GDPR).

I write and maintain the tests for these parts, and the matching sections of `README.md`, `docs/DATA.md` and `docs/ARCHITECTURE.md`.

## 2. Architecture

```mermaid
flowchart LR
    subgraph UI["Interface (Streamlit)"]
        APP["app.py<br/>st.navigation"] --> CHAT["pages/chat.py<br/>customer chat"]
        APP --> ADMIN["pages/admin.py<br/>workshop admin"]
    end
    subgraph LOGIC["Application logic (garagedesk/)"]
        AGENT["agent.py<br/>agent loop"]
        TOOLS["tools.py<br/>run_tool()"]
        SCHED["scheduling.py<br/>free slots"]
        PHOTOS["photos.py<br/>read + check photo"]
        ADM["admin.py<br/>status rules, history"]
        NOTIFY["notify.py<br/>workshop answers"]
        PROMPTS["prompts.py"]
        SCHEMAS["schemas.py<br/>Booking, tool args"]
    end
    subgraph AI["AI access"]
        LLM["llm.py<br/>only module importing google-genai"]
    end
    subgraph DATA["Data"]
        STORE["store.py<br/>only module reading/writing data"]
        SHOP[("shop.json")]
        BOOK[("bookings<br/>JSON now, hosted DB when deployed")]
        DOCS[("shop_docs/*.md")]
    end
    CHAT --> AGENT
    CHAT --> PHOTOS
    CHAT --> NOTIFY
    ADMIN --> ADM
    AGENT --> LLM
    AGENT --> TOOLS
    PHOTOS --> LLM
    TOOLS --> SCHED
    TOOLS --> STORE
    ADM --> STORE
    NOTIFY --> STORE
    STORE --> SHOP
    STORE --> BOOK
    LLM --> GEM(["Gemini<br/>Interactions API"])
```

The rule that shapes the interface is that **the pages show and collect, and never decide**. A page never builds a prompt, never calls the model and never opens a data file. It calls functions in `garagedesk/` and draws what they return. Each module has one job, so the chat could be replaced by a terminal script without touching the logic.

## 3. The interface

### 3.1 Customer chat (`pages/chat.py`)

| Element | How it works | Why |
|---|---|---|
| Chat history | One conversation per browser tab, kept in `st.session_state` together with the Interactions API's `previous_interaction_id`. | Streamlit reruns the file on every message, so whatever must last lives in the session. |
| Input | `st.chat_input(..., submit_mode="disable")`. | A second message sent during a reply would fork the conversation. |
| Booking card | `book_slot` and `cancel_booking` only *propose*. A card with **Confirm** and **Cancel** appears, and only the click writes. The slot is checked again at click time. | A destructive or binding action is approved in code, not by the model (handbook ch. 5 and 8). |
| Photo upload | 📎 in the chat input accepts PNG, JPG or WEBP. The photo is read **once** into a checked `WarningLightReading` (structured output). The agent gets a one-line note, not the image. | An image in the conversation costs about 1,000 tokens on every later message. A service Gemini invents is dropped in code. |
| Workshop answers | While a booking made in this tab can still change, a fragment checks every 10 s (`st.fragment(run_every=…)`) and writes "✅ the workshop confirmed GD-0004" into the chat. The agent learns it from a note. | The customer sees the answer without asking. The check never interrupts a reply in progress. |
| Tool log | The sidebar shows what each tool was called with and returned. | The data, not the reply, is the record of what happened. |

### 3.2 Workshop admin (`pages/admin.py`)

| Element | How it works |
|---|---|
| Access | One password from `ADMIN_PASSWORD` (`.env` locally, the host's secrets when deployed), compared in constant time. With no password set, the page stays closed. |
| Overview | Counters for new requests, urgent open jobs and jobs today. |
| New requests | `pending` bookings, most urgent first. Each card shows the car, plate, problem in the customer's words, urgency and contact, with **Confirm** and **Refuse** buttons. |
| Upcoming | `confirmed` jobs with a note field and **Done**, **Did not come** and **Cancel** buttons. |
| Car history | Every booking with the same plate, with the mechanic's notes (`00 gd 01` = `00-GD-01`). |
| All bookings | One table. |

The allowed status changes live in `garagedesk/admin.py`, not in the page.

### 3.3 Compliance on screen (to build)

- **AI disclosure:** a permanent line under the chat title, "You are chatting with an AI assistant. A person at the workshop confirms every booking", and the same sentence in the assistant's first message.
- **Personal data:** a short notice before the first booking says what is stored (name, car, optional phone and plate, the problem), why (to do the job and reach the customer), and for how long.

## 4. The data

### 4.1 The shop (`data/shop.json`)

The shop has 7 services, each with a price, duration, whether it needs a lift, and typical symptoms. It has **4 mechanics and 3 lifts**, opening hours of Mon–Fri 08:30–18:00, a lunch break from 12:30 to 13:30, and 30-minute slots. There is one more mechanic than lifts on purpose: with equal numbers, the rule "a lift free for the whole job" would never decide anything.

### 4.2 The booking record

One booking is one visit, defined once as `Booking` in `garagedesk/schemas.py` and validated on every write. There is no separate car or customer table: **a car's history is every booking with its plate.**

| Group | Fields |
|---|---|
| Identity | `reference` (GD-0001), `status`, `created_at` |
| Customer | `customer_name`, `phone` (optional) |
| Car | `car` (make and model), `plate` (optional) |
| Job | `problem` (the customer's words), `urgency` (`routine` / `soon` / `urgent`), `service`, `service_name`, `price_eur` (as quoted), `start`, `end`, `mechanic`, `lift` |
| Later | `admin_summary` (written by Gemini), `admin_note` (after the visit) |

```
Confirm in chat ──> pending ──admin──> confirmed ──> done
                       │                   ├──────> missed
                       └──> cancelled <────┘
```

### 4.3 The shop's documents (`shop_docs/`)

| Document | Content | Size |
|---|---|---|
| `price_list.md` | services with price and time, hourly rate, parts, payment | ~330 words |
| `faq.md` | hours, address, booking, on the day, which cars | ~330 words |
| `warranty.md` | coverage and duration, exclusions, how to claim | ~230 words |
| `cancellation.md` | cancelling, changing the time, no-shows, when the shop cancels | ~230 words |

They are Markdown, about 1,500 tokens in all, and split by `##` into about 20 sections. A test fails if the prices or hours in them drift from `shop.json`.

### 4.4 Sample images (`samples/warning_lights/`)

Eight dashboard images drawn by our own script, so there are no third-party images and no real car or plate. They cover six warning lights, one dashboard with no light lit, and one blurred, tilted photo. `labels.json` gives the expected service and urgency for each. First check (gemini-3.5-flash-lite, one run): the right service on 8 of 8; urgency differed once. Real dashboard photos will be added with the plate out of frame and EXIF removed.

### 4.5 Where the data lives, and personal data

- **Locally:** JSON files behind `store.py`.
- **When deployed:** Streamlit Community Cloud does not keep files, so bookings move to a hosted database behind the same `store.py` functions, and no page changes (with Tymur).
- **Personal data:** a booking holds a name, an optional phone and an optional plate. We collect nothing else. All data in the repository is invented. Proposed retention is 12 months after the visit (to be confirmed by the team).

## 5. Scope

**Built and tested (32 offline tests):** the booking record and statuses; shop data; four documents; eight sample images with labels; photo upload and reading; the admin page; in-chat notifications.

**Committed for the final submission:**
1. Move the click logic (re-checking the slot, writing the booking, building the note for the model) out of `pages/chat.py` into `garagedesk/`, so the interface only shows and collects.
2. Show the AI disclosure and personal-data notice.
3. Choosing a time: clickable slot buttons for the free times `check_availability` returns, next to typing.
4. Friendly error messages by `status_code` (429: wait, 5xx: try again, 404: new conversation).
5. Show the Gemini-written `admin_summary` on the admin cards once the backend writes it.
6. Real dashboard photos, and the photo set scored in two runs.
7. AppTest tests for the chat's Confirm flow.

**Stretch:** a calendar view of the week on the admin page; SMS or e-mail notifications; a customer page listing their bookings.

**Out of scope:** customer accounts, payments, several workshops.

## 6. Timeline

| Week | My work |
|---|---|
| 7–13 Dec | Merge this branch. Move the click logic into `garagedesk/`. AI and personal-data notices. Error messages. |
| 14–20 Dec | Time-slot buttons. `admin_summary` on the admin page. Admin and chat working on the hosted database (with Tymur). First deployment check of both pages. |
| 21–27 Dec | Real photos, photo set scored in two runs. AppTest for the chat. Interface polish, including phone width. |
| 28 Dec–3 Jan | My sections of README, DATA and ARCHITECTURE. Fresh-clone check. Demo data and script for the defence. |

## 7. Risks

| Risk | What we do |
|---|---|
| Bookings lost on the deployed app | Move to the hosted database before anyone else uses the app; check after a reboot. |
| Notifications only reach an open tab | Say so in the app; the customer can always ask the assistant by reference. |
| The admin password leaks | It is only in `.env` and the host's secrets. `.gitignore` ignores every `.env*` except `.env.example`. |
| The model misreads a photo | Code checks the service against `shop.json`; the photo set measures the error rate after every prompt or model change. |
