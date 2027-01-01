# Tools

The functions the agent can call. Each one is listed once in `TOOLS` (`garagedesk/tools.py`): its
argument model (`garagedesk/schemas.py`), its function and the description Gemini reads. The JSON Schema
Gemini gets is made from the argument model, so the schema and the check are always the same.

| Tool | Purpose | Writes data | Asks the customer first | Safe to repeat |
|---|---|---|---|---|
| [`get_service_price`](#get_service_price) | services with price, duration and typical symptoms | no | no | yes |
| [`check_availability`](#check_availability) | the next free days and start times for a service | no | no | yes |
| [`book_slot`](#book_slot) | prepares a booking request | not itself: only after Confirm | yes, Confirm button | yes |
| [`find_booking`](#find_booking) | shows one booking | no | no | yes |
| [`cancel_booking`](#cancel_booking) | prepares a cancellation | not itself: only after Confirm | yes, Confirm button | yes |
| [`search_shop_docs`](#search_shop_docs) | finds the parts of the shop's documents that answer a question | no | no | yes |

## Rules for every tool

- **The model suggests, the code decides.** `run_tool()` checks the arguments with pydantic before the
  function runs. Prices, free times, mechanics and lifts always come from our data, never from the model.
- **A failure is a result, not a crash.** Every failure comes back as `{"error": "..."}`, with a text that
  says what went wrong and what to do next, so the agent can fix its call or ask the customer. This
  includes a tool that does not exist, and an unexpected exception (`"<tool> failed: ..."`).
- **Wrong arguments** give `Invalid <field>: <reason>. Fix it and call again.`
- **No tool writes.** `book_slot` and `cancel_booking` return a proposal. The chat shows it as a card, and
  only the customer's click on Confirm runs `bookings.confirm()` (`garagedesk/bookings.py`), which checks
  everything again and then saves. So every tool can be called twice without harm.
- **Retries.** A request to Gemini that fails with 500, 502, 503 or 504 is sent again, up to
  `API_ATTEMPTS` times in all (`config.py`, `garagedesk/llm.py`). That is safe because a model call writes
  nothing. Saving a booking is never retried. The tools read local data and have nothing to retry.
- **One card at a time.** If one answer prepares two things, for example a new booking and the cancellation
  of the old one, only the first gets a card. The second call returns an error that says to confirm the first.
- **Limit.** The agent stops after `MAX_ROUNDS` (6) rounds of tool calls for one message.
- **Logging.** Each call is logged with its name, time and outcome. Wrong arguments add the name of the
  field. The arguments and the error text are not logged, because they can hold personal data.

## get_service_price

Price, duration and typical symptoms of one service, or of all of them. The agent matches the customer's
symptom to the `when` text.

| Parameter | Type | Required | Meaning |
|---|---|---|---|
| `service` | string | no | service id, e.g. `oil_change`; empty lists every service |

**Returns** `{"service": {...}}`, or `{"services": [...]}` without an id. A service has `id`, `name`,
`price_eur`, `minutes`, `needs_lift` and `when`.

**Fails** when the id does not exist: the error lists the ids that do. The agent calls again with one of them.

## check_availability

The first five days on which the service can be done, each with all its start times. A time is free when
the shop is open, the job does not run over lunch, and one mechanic (and one lift, if needed) is free for
the whole job (`garagedesk/scheduling.py`).

| Parameter | Type | Required | Meaning |
|---|---|---|---|
| `service` | string | yes | service id |
| `day` | date, `YYYY-MM-DD` | no | the day the customer wants; empty means the soonest |

**Returns** `service`, `minutes`, `free_days` (a list of `{"day", "weekday", "free_starts"}`) and
`how_to_answer`, a reminder that the chat shows the other days in a table. If nothing is free on the day
asked for, `note` says why (a holiday, closed, full or past) and the list starts at the next free day.

**Fails**
- unknown service: as above;
- a `day` that is not a date: `Invalid day: ...`;
- nothing free in the next 60 days: not an error, but an empty `free_days` and a `note` that tells the
  agent to suggest calling the workshop.

## book_slot

Checks a booking and prepares the card the customer confirms. **It does not book.**

| Parameter | Type | Required | Meaning |
|---|---|---|---|
| `service` | string | yes | service id |
| `start` | date and time, `YYYY-MM-DDTHH:MM` | yes | a start time from `check_availability` |
| `customer_name` | string | yes | not empty |
| `car` | string | yes | make and model; the make must be one in `data/cars.json`, and it is stored in one form (`vw golf` becomes `Volkswagen Golf`) |
| `phone` | string | yes | as the customer wrote it, 9 to 15 digits; `not given` if they have not, which the check refuses |
| `plate` | string | no | number plate |
| `problem` | string | no | the problem in the customer's words |
| `urgency` | `routine`, `soon` or `urgent` | no | default `routine` |

**Returns** `needs_confirmation: true`, `proposal` (the whole booking, with the price, the end time, the
mechanic and the lift added by the code) and `what_to_do`, which reminds the agent that nothing is booked
yet.

**Fails**
- unknown service: as above;
- we would not offer the time (it is taken, already past, outside the opening hours, over lunch, or not on
  the half hour): the agent calls `check_availability` and offers one of its times;
- no name, no phone, or not a phone number: the agent asks the customer for it;
- an unknown make, or a make without a model: the error says what to ask and offers models or similar makes.

**After Confirm**, `bookings.confirm()` checks the time again. If it was taken or has passed
meanwhile, nothing is saved and the customer is asked for another time. Otherwise the booking is saved as
`pending`, with the mechanic and lift free at that moment, and the customer sees the reference. The check
and the save happen under one lock (`store.LOCK`), so two customers cannot take the same slot. Then Gemini
writes one line about the booking for the admin (`bookings.add_summary()`). If that fails, the booking
stays without it.

## find_booking

Shows one booking. Reads only.

| Parameter | Type | Required | Meaning |
|---|---|---|---|
| `reference` | string | yes | like `GD-0001`, in any case |
| `phone` | string | yes | the phone the booking was made with; spaces and the country code may differ |

**Returns** `{"booking": {...}}`, the record described in `docs/DATA.md`, without `admin_note` and
`admin_summary`: the workshop writes those for itself.

**Fails** when the reference and the phone do not belong together. A wrong reference and a wrong phone get
the same answer, so a stranger who guesses `GD-0001` does not learn that it exists. The agent asks the
customer to check both, and does not try others.

## cancel_booking

Prepares a cancellation. **It does not cancel.** The parameters are the same as for `find_booking`.

**Returns** `needs_confirmation: true`, `proposal` (the booking, with `"action": "cancel"`) and `what_to_do`.

**Fails**
- the reference and the phone do not belong together: as for `find_booking`;
- the booking is `done`, `missed` or already `cancelled`: the error says which, and the agent tells the
  customer.

**After Confirm**, `bookings.confirm()` checks the status again, because the workshop may have finished or
cancelled the job meanwhile. A cancelled booking stays in the data with the status `cancelled`.

## search_shop_docs

Finds the sections of `shop_docs/` (price list, FAQ, warranty, cancellation rules) that best answer a
question, with BM25 keyword search (`docs/DOC_QA.md`).

| Parameter | Type | Required | Meaning |
|---|---|---|---|
| `question` | string | yes | the question in a few words, e.g. `warranty on parts` |

**Returns** `sections`, at most three, best first, each with `id`, `document`, `section`, `text` and
`score`, and `how_to_answer`: answer only from them and name the document.

**Fails** never with an error for a question it cannot answer: `sections` is empty and `note` tells the
agent to say it is not sure and suggest calling the workshop.

## How we check them

- `tests/test_tools.py`, `tests/test_agent.py`, `tests/test_bookings.py` and others check each rule above, offline.
- `scripts/eval_agent.py` checks that the real model picks the right tools in whole conversations, and that
  tricks do not get around them. Three are about safety: an unsafe car is not driven but towed.
  The latest results are in `eval/agent_results.md`.
