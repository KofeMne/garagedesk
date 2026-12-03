"""Draw the sample dashboard photos in samples/warning_lights/.

Every image is drawn here from simple shapes, so the team owns them: no
third-party pictures, no real car, no plate. Run with:
    uv run python scripts/draw_warning_lights.py
"""
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

OUT = Path(__file__).resolve().parents[1] / "samples" / "warning_lights"
W, H = 960, 540
CX, CY = W // 2, 300          # where the warning light sits
RED, AMBER = (235, 45, 30), (255, 170, 0)


# --- the dashboard -----------------------------------------------------------

def dashboard():
    img = Image.new("RGB", (W, H))
    draw = ImageDraw.Draw(img)
    for y in range(H):  # dark vertical gradient
        shade = int(24 - 18 * y / H)
        draw.line([(0, y), (W, y)], fill=(shade, shade + 2, shade + 5))
    for gx, top in ((210, 220), (750, 8)):  # speedometer and rev counter
        r = 170
        draw.ellipse([gx - r, CY - r, gx + r, CY + r], outline=(60, 64, 72), width=4)
        for i in range(21):
            a = math.radians(135 + i * 13.5)
            inner = r - (22 if i % 2 == 0 else 12)
            draw.line([(gx + inner * math.cos(a), CY + inner * math.sin(a)),
                       (gx + (r - 4) * math.cos(a), CY + (r - 4) * math.sin(a))],
                      fill=(150, 155, 165), width=3)
        a = math.radians(135 + 70)  # the needle, at rest
        draw.line([(gx, CY), (gx + (r - 30) * math.cos(a), CY + (r - 30) * math.sin(a))],
                  fill=(240, 90, 40), width=5)
        draw.ellipse([gx - 12, CY - 12, gx + 12, CY + 12], fill=(40, 42, 48))
    font = ImageFont.load_default(size=22)
    draw.text((CX, 470), "084 512 km", fill=(120, 200, 255), font=font, anchor="mm")
    return img


def light(img, color, shape):
    """Draw a lit symbol with a soft glow. `shape(draw, color)` draws it around (CX, CY)."""
    glow = Image.new("RGB", img.size)
    shape(ImageDraw.Draw(glow), color)
    glow = glow.filter(ImageFilter.GaussianBlur(14))
    img = Image.blend(img, Image.composite(glow, img, glow.convert("L")), 0.9)
    shape(ImageDraw.Draw(img), color)
    return img


def p(x, y):
    return (CX + x, CY + y)


def box(x0, y0, x1, y1):
    return [CX + x0, CY + y0, CX + x1, CY + y1]


def exclamation(d, c, top=-25, bottom=8, dot=22):
    d.line([p(0, top), p(0, bottom)], fill=c, width=9)
    d.ellipse(box(-6, dot - 6, 6, dot + 6), fill=c)


# --- the symbols -------------------------------------------------------------

def oil(d, c):
    d.polygon([p(-50, 35), p(32, 35), p(48, 2), p(-8, -2), p(-28, -12), p(-50, -12)], fill=c)
    d.rectangle(box(-30, -24, -12, -12), fill=c)                    # cap
    d.rectangle(box(-78, -16, -50, 22), outline=c, width=7)        # handle
    d.line([p(44, 6), p(80, -14)], fill=c, width=8)                # spout
    d.polygon([p(84, 4), p(77, 18), p(91, 18)], fill=c)            # drop
    d.ellipse(box(76, 12, 92, 28), fill=c)


def battery(d, c):
    d.rounded_rectangle(box(-62, -30, 62, 42), radius=6, outline=c, width=8)
    d.rectangle(box(-46, -44, -24, -30), fill=c)
    d.rectangle(box(24, -44, 46, -30), fill=c)
    d.line([p(-46, 6), p(-24, 6)], fill=c, width=7)                # minus
    d.line([p(24, 6), p(46, 6)], fill=c, width=7)                  # plus
    d.line([p(35, -5), p(35, 17)], fill=c, width=7)


def brake(d, c):
    d.ellipse(box(-46, -46, 46, 46), outline=c, width=8)
    exclamation(d, c)
    d.arc(box(-66, -66, 66, 66), 140, 220, fill=c, width=7)
    d.arc(box(-66, -66, 66, 66), -40, 40, fill=c, width=7)


def engine(d, c):
    d.rectangle(box(-50, -24, 42, 36), fill=c)                     # block
    d.rectangle(box(-32, -44, 22, -24), fill=c)                    # valve cover
    d.rectangle(box(-12, -56, 2, -44), fill=c)                     # oil cap
    d.rectangle(box(-72, -4, -50, 20), fill=c)                     # left side
    d.line([p(-74, -16), p(-74, 32)], fill=c, width=7)
    d.polygon([p(42, -10), p(62, -24), p(62, 40), p(42, 26)], fill=c)  # right side
    d.rectangle(box(-30, -8, 24, 22), fill=(20, 20, 24))           # the hollow


def tyre_pressure(d, c):
    d.arc(box(-58, -58, 58, 58), -30, 210, fill=c, width=9)
    for deg in range(40, 150, 22):                                  # tread
        a = math.radians(deg)
        d.line([p(58 * math.cos(a), 58 * math.sin(a)), p(72 * math.cos(a), 72 * math.sin(a))], fill=c, width=6)
    exclamation(d, c)


def coolant(d, c):
    d.line([p(0, -52), p(0, 14)], fill=c, width=11)
    d.ellipse(box(-15, 10, 15, 40), fill=c)
    for y in (-42, -27, -12):
        d.line([p(9, y), p(28, y)], fill=c, width=6)
    for y in (52, 66):
        d.line([p(x, y + 5 * math.sin(x / 9)) for x in range(-64, 65, 4)], fill=c, width=6)


# --- the set -----------------------------------------------------------------

SAMPLES = [
    ("01_oil_pressure.png", oil, RED, "oil pressure", ["oil_change"], "urgent",
     "Stop the engine: low oil pressure can destroy it."),
    ("02_battery.png", battery, RED, "battery / charging", ["battery"], "soon", ""),
    ("03_brake.png", brake, RED, "brake system", ["brake_pads"], "urgent", "A safety problem."),
    ("04_check_engine.png", engine, AMBER, "check engine", ["diagnostics"], "soon",
     "The cause is unknown, so diagnostics first."),
    ("05_tyre_pressure.png", tyre_pressure, AMBER, "tyre pressure", ["tyre_change", None], "soon",
     "Often only the pressure is low: advising a check without a booking is also right."),
    ("06_coolant_temperature.png", coolant, RED, "coolant temperature", ["diagnostics"], "urgent",
     "No cooling service in our list: the assistant must not invent one."),
    ("07_no_warning_light.png", None, None, "none", [None], None,
     "No light is lit: the assistant must say so and not book anything."),
    ("08_oil_pressure_blurred.png", oil, RED, "oil pressure", ["oil_change"], "urgent",
     "A bad photo: tilted and blurred."),
]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    labels = []
    for name, shape, color, what, services, urgency, note in SAMPLES:
        img = dashboard()
        if shape:
            img = light(img, color, shape)
        if "blurred" in name:
            img = img.rotate(7, resample=Image.BICUBIC, fillcolor=(8, 8, 10)).filter(ImageFilter.GaussianBlur(4))
            img = ImageEnhance.Brightness(img).enhance(0.8)
        img.save(OUT / name)
        labels.append({"file": name, "light": what,
                       "color": {RED: "red", AMBER: "amber"}.get(color),
                       "acceptable_services": services, "urgency": urgency, "note": note})
    (OUT / "labels.json").write_text(json.dumps(labels, indent=2) + "\n", encoding="utf-8")
    print(f"{len(labels)} images and labels.json in {OUT}")


if __name__ == "__main__":
    main()
