"""Car makes and models (data/cars.json): what the admin chooses from, and the check on the car a
customer gives in the chat.

A car is "make model". The make must be one we know (or a common short name: VW, Mercedes, Skoda
without the accent); the model is required, and a model not in our list is accepted, since lists of
models are never complete. The car is stored in one form: "vw golf" becomes "Volkswagen Golf".
"""
import difflib
import json
import re
import unicodedata
from functools import cache

import config

CARS_FILE = config.ROOT / "data" / "cars.json"

# What a model writes when it has no model to give: "(model not specified)", "unknown", "n/a".
NO_MODEL = re.compile(r"\(.*?\)|\b(unknown|unspecified|not specified|not given|n/?a|none|model|any|other)\b", re.I)


@cache
def _data():
    return json.loads(CARS_FILE.read_text(encoding="utf-8"))


def makes():
    return sorted(_data()["makes"], key=_key)


def models(make):
    return _data()["makes"].get(make, [])


def _key(text):
    """For comparing: lower case, no accents, '-' as a space. One character per character of `text`,
    so a match on the key has the same length in the original."""
    plain = "".join(unicodedata.normalize("NFKD", ch)[0] for ch in text)
    return plain.lower().replace("-", " ")


def _starts_with(text, name):
    """True if `text` is `name`, or `name` followed by a space (compared as keys)."""
    t, n = _key(text), _key(name)
    return t == n or t.startswith(n + " ")


def normalize(car):
    """'vw golf 1.6 tdi' -> 'Volkswagen Golf 1.6 tdi'. Raises ValueError with what to ask the customer."""
    car = " ".join((car or "").split())
    names = {make: (make, "") for make in _data()["makes"]}
    for alias, target in _data()["aliases"].items():   # 'Range Rover' -> make Land Rover, model 'Range Rover ...'
        make = next(m for m in sorted(_data()["makes"], key=len, reverse=True) if target.startswith(m))
        names[alias] = (make, target[len(make):].strip())
    found = max((name for name in names if _starts_with(car, name)), key=len, default=None)
    if found is None:
        raise ValueError(f"'{car}' does not start with a car make we know. " + _guess(car, names))
    make, model_start = names[found]
    model = " ".join(filter(None, [model_start, car[len(found):].strip(" -")]))
    if not any(ch.isalnum() for ch in NO_MODEL.sub("", model)):
        raise ValueError(f"which {make} model is it? Ask the customer and offer these: "
                         f"{', '.join(models(make))} (another {make} model is fine too)")
    known = max((m for m in models(make) if _starts_with(model, m)), key=len, default=None)
    if known:  # the model as we write it, then whatever the customer added ('1.6 TDI')
        model = " ".join(filter(None, [known, model[len(known):].strip()]))
    return f"{make} {model}"


def _guess(car, names):
    """What to ask when the make is unknown: the makes closest to what was typed, if any (a typo)."""
    first = " ".join(car.split()[:2])
    keys = {_key(name): names[name][0] for name in names}
    close = []
    for typed in (first, car.split()[0] if car.split() else ""):
        for match in difflib.get_close_matches(_key(typed), keys, n=3, cutoff=0.75):
            if keys[match] not in close:
                close.append(keys[match])
    if close:
        return f"Did they mean {' or '.join(close)}? Ask the customer to check the make and give the model."
    return "Ask the customer for the make and model, e.g. 'Dacia Sandero'."
