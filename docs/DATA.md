# Data

GarageDesk keeps two kinds of data: the **shop** (fixed, written by us) and the
**bookings** (written by the app).

| File | What it holds | In git? |
|---|---|---|
| `data/shop.json` | services with price, duration and whether they need a lift; mechanics; lifts; opening hours | yes |
| `data/bookings.json` | every booking the app made | no (`.gitignore`) |
| `data/demo_bookings.json` | three example bookings for one car, for the demo and the tests | yes |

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
| `reference` | `GD-0003` | store | the customer quotes it to check or cancel |
| `status` | `pending` | store, then admin | see below |
| `created_at` | `2026-12-03T17:20` | store | the admin sees the newest requests first |
| `customer_name` | `Ana Demo` | Gemini, from the chat | who is coming |
| `phone` | `+351 900 000 001` | Gemini, optional | the admin can call if the slot changes |
| `car` | `Dacia Sandero` | Gemini | the mechanic prepares the right parts |
| `plate` | `00-GD-01` | Gemini, optional | links the visit to the car's history |
| `problem` | "The brakes squeak when I stop" | Gemini, the customer's words | the mechanic reads what the customer actually said |
| `urgency` | `soon` | Gemini: `routine` / `soon` / `urgent` | the admin handles safety problems first |
| `service`, `service_name` | `brake_pads` | Gemini picks, code checks it exists | what job is done |
| `price_eur` | `120.0` | code, from `shop.json` | the price stays as quoted if the price list changes |
| `start`, `end` | `2026-12-09T09:00` | code (`scheduling.py`) | the slot |
| `mechanic`, `lift` | `Mechanic 1`, `Lift 1` | code (`scheduling.py`) | the resources it holds; `lift` is `null` when not needed |
| `admin_summary` | "Dacia Sandero, squeaking brakes, soon." | Gemini, later | one line for the admin page |
| `admin_note` | "Pads replaced, discs OK." | admin, after the visit | the history the next visit reads |

### Status

```
customer presses Confirm ──> pending ──admin confirms──> confirmed ──job done──> done
                               │                            │
                               └──────────> cancelled <─────┘   (customer or admin)
```

Every status except `cancelled` holds a mechanic and a lift for its time.

## Personal data (GDPR)

A booking holds a name, an optional phone and an optional plate, which is
personal data in the EU. We ask only for what the shop needs to do the job and
reach the customer; phone and plate are optional. All names, phones and plates
in this repository are invented. Retention: to be decided by the team
(proposal: bookings deleted 12 months after the visit).
