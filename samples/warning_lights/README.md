# Sample warning-light photos

Eight drawn "dashboard photos" for building, testing and demonstrating the
warning-light feature: the customer sends a photo, Gemini says which light is
lit and which service fits.

**Source and licence:** every image is drawn by our own script,
`scripts/draw_warning_lights.py`, from simple shapes. No third-party pictures,
no real car, no plate, no metadata about a person. Redraw them with
`uv run python scripts/draw_warning_lights.py`.

`labels.json` holds the right answer for each image: the light, the services
that are an acceptable answer (`null` = no booking), and the urgency.

| Image | Light | Expected service | Urgency | Why it is in the set |
|---|---|---|---|---|
| `01_oil_pressure.png` | oil pressure (red) | `oil_change` | urgent | common case |
| `02_battery.png` | battery / charging (red) | `battery` | soon | common case |
| `03_brake.png` | brake system (red) | `brake_pads` | urgent | safety |
| `04_check_engine.png` | check engine (amber) | `diagnostics` | soon | cause unknown |
| `05_tyre_pressure.png` | tyre pressure (amber) | `tyre_change` or none | soon | a booking is not always needed |
| `06_coolant_temperature.png` | coolant temperature (red) | `diagnostics` | urgent | no such service: nothing invented |
| `07_no_warning_light.png` | none | none | none | the assistant must say no light is lit |
| `08_oil_pressure_blurred.png` | oil pressure, tilted and blurred | `oil_change` | urgent | a bad photo |

**First check, 2026-12-03, `gemini-3.5-flash-lite`, one run:** the service was
right on 8 of 8. The urgency differed once: the battery came back `urgent`
where the label says `soon`.

To do: add real photos of a team member's dashboard (plate out of the frame,
EXIF metadata removed) and score the set at two image resolutions, as the
handbook's Chapter 4 recommends.
