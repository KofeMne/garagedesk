"""Logging: one place that decides what the app writes to its log, and how.

Locally the log goes to the terminal that runs `streamlit run`; on Streamlit
Cloud it shows under "Manage app". Each line is one event with key=value fields,
so it is easy to search ("tool=search_shop_docs", "ms=") and to read.

What we never log: the customer's message, names, phone numbers, number plates
(docs/DATA.md, personal data). We log what happened (which tool, how long, which
document section), not what the customer wrote.
"""
import logging
import sys
import time
from contextlib import contextmanager

import config

log = logging.getLogger("garagedesk")


def setup():
    """Send the app's log lines to stderr. Safe to call on every Streamlit rerun: it only adds one handler."""
    if any(getattr(h, "_garagedesk", False) for h in log.handlers):
        return
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    handler._garagedesk = True
    log.addHandler(handler)
    log.setLevel(config.LOG_LEVEL)
    log.propagate = False


def fields(**values):
    """key=value pairs for a log line, in the order given."""
    return " ".join(f"{key}={value}" for key, value in values.items())


@contextmanager
def span(name, **values):
    """Time a block and log it as one line: `llm.ask ms=812 round=1`.
    If the block raises, the line says so (level ERROR) and the error goes on up."""
    start = time.perf_counter()
    try:
        yield values  # the block may add fields, e.g. values["status"] = "completed"
    except Exception as error:
        ms = round((time.perf_counter() - start) * 1000)
        log.error("%s failed %s", name, fields(ms=ms, error=type(error).__name__, **values))
        raise
    ms = round((time.perf_counter() - start) * 1000)
    log.info("%s %s", name, fields(ms=ms, **values))
