# Data

GarageDesk keeps two kinds of data: the **shop** (fixed, written by us) and the
**bookings** (written by the app).

| File | What it holds | In git? |
|---|---|---|
| `data/shop.json` | services with price, duration and whether they need a lift; mechanics; lifts; opening hours; holidays (`closed_days`: `"MM-DD"` every year, `"YYYY-MM-DD"` once, for the ones that move with Easter) | yes |
| `data/cars.json` | the car makes the workshop works on, their common models, short names (VW, Mercedes) | yes |
| `data/bookings.json` | every booking the app made | no (`.gitignore`) |
| `data/demo_bookings.json` | three example bookings for one car, for the demo and the tests | yes |
| `shop_docs/*.md` | price list, FAQ, warranty, cancellation rules (see below) | yes |
| `samples/warning_lights/` | eight drawn dashboard photos with their expected answers ([README](../samples/warning_lights/README.md)) | yes |

The shop has **4 mechanics and 3 lifts**, as the proposal says. There is one
mechanic more than lifts on purpose: with equal numbers, every lift job would
already be limited by the mechanics, and the "lift free for the whole job" rule
would never decide anything. With 4 and 3, four lift jobs at once are refused
for want of a lift although a mechanic is free.

To start the app with the example bookings: `cp data/demo_bookings.json data/bookings.json`.

## The booking record

One booking is one visit to the workshop. It is defined once, as `Booking` in
`garagedesk/schemas.py`, and `store.add_booking()` checks every new booking
against it. There is no separate "car" or "customer" table: **a car's repair
history is every booking with its plate**, oldest first.

| Field | Example | Who fills it | Why we need it |
|---|---|---|---|
| `reference` | `GD-0003` | store | the customer quotes it, with the phone, to check or cancel |
| `status` | `pending` | store, then admin | see below |
| `created_at` | `2026-12-03T17:20` | store | the admin sees the newest requests first |
| `customer_name` | `Ana Demo` | Gemini, from the chat | who is coming |
| `phone` | `+351900000001` | Gemini, required; code checks it (9 to 15 digits) and stores it as digits with the `+` (`schemas.phone_key`) | with the reference, the customer looks up or cancels a booking; the admin can call if the slot changes |
| `car` | `Dacia Sandero` | Gemini, or the admin from a list; code checks the make is one we know (`data/cars.json`) and a model is given, and writes it in one form (`vw golf` → `Volkswagen Golf`) | the mechanic prepares the right parts |
| `plate` | `00-GD-01` | Gemini, optional | links the visit to the car's history |
| `problem` | "The brakes squeak when I stop" | Gemini, the customer's words | the mechanic reads what the customer actually said |
| `urgency` | `soon` | Gemini: `routine` / `soon` / `urgent` | the admin handles safety problems first |
| `service`, `service_name` | `brake_pads` | Gemini picks, code checks it exists | what job is done |
| `price_eur` | `120.0` | code, from `shop.json` | the price stays as quoted if the price list changes |
| `start`, `end` | `2026-12-09T09:00` | code (`scheduling.py`) | the slot |
| `mechanic`, `lift` | `Mechanic 1`, `Lift 1` | code (`scheduling.py`) | the resources it holds; `lift` is `null` when not needed |
| `admin_summary` | "Dacia Sandero, squeaking brakes, soon." | Gemini, just after the customer sees the reference, from the car, service, problem and urgency only (`garagedesk/summary.py`); empty if the call fails | one line for the admin page |
| `admin_note` | "Pads replaced, discs OK." | admin, after the visit | the history the next visit reads |

### Status

```
customer presses Confirm ──> pending ──admin confirms──> confirmed ──job done──> done
                               │                            │
                               └──────────> cancelled <─────┘   (customer or admin)
```

A booking the admin enters on the admin page (+ Add booking, e.g. after a phone call)
starts as `confirmed`: the admin took it, so there is nothing to confirm.

A `confirmed` booking whose customer did not come becomes `missed`
(`shop_docs/cancellation.md`). Every status except `cancelled` holds a mechanic
and a lift for its time.

## The shop's documents

What the assistant answers questions from (prices, opening hours, warranty,
cancelling). They live in `shop_docs/`, in git, because the app only reads them.

| File | What it answers | Words |
|---|---|---|
| `shop_docs/price_list.md` | standard services with price and time, hourly rate, parts, payment | ~330 |
| `shop_docs/faq.md` | hours, address, how booking works, on the day, which cars | ~330 |
| `shop_docs/warranty.md` | what is covered and for how long, what is not, how to claim | ~230 |
| `shop_docs/cancellation.md` | cancelling, changing the time, no-shows, when the shop cancels | ~230 |

- **Format:** Markdown. One `#` title per file, one `##` section per topic, so a
  document splits cleanly into about 20 sections of 30 to 150 words each.
- **Size:** about 1,100 words in all, roughly 1,500 tokens: all four fit in one
  request many times over.
- **One source of truth:** the prices in the price list and the hours in the FAQ
  repeat `data/shop.json`. `tests/test_shop_docs.py` fails if they drift apart,
  so change both together.
- **Rules the code must keep:** the cancellation document promises free
  cancellation at any time before the start, which `cancel_booking` does today.
  A new rule written there (a deadline, a fee) must be built in the code too.

## Personal data (GDPR)

A booking holds a name, a phone and an optional plate, which is
personal data in the EU. We ask only for what the shop needs to do the job and
reach the customer; the phone is required because, with the reference, it proves a
booking is the customer's own; the plate is optional. All names, phones and plates
in this repository are invented.

**Retention.** In a real workshop a booking is deleted 24 months after the visit:
as long as the longest warranty, 2 years on parts (`shop_docs/warranty.md`), so a
warranty claim always finds its booking. The demo app deletes every booking when
the course ends.

**What the customer is told.** Above the Confirm button of every booking the chat says
what is stored, for how long, and asks not to enter real personal data:
the demo runs on the free Gemini tier, where Google may use what is sent to it.
A real launch would need a paid tier, a data processing agreement with Google,
a privacy notice and deletion on request.
