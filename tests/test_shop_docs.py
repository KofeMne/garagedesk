"""The shop's documents must not contradict data/shop.json. Run with:  uv run pytest"""
import re

import config
from garagedesk import store

DOCS = config.ROOT / "shop_docs"


def test_the_four_documents_exist():
    assert sorted(p.name for p in DOCS.glob("*.md")) == [
        "cancellation.md", "faq.md", "price_list.md", "warranty.md"]


def test_price_list_matches_the_shop_data():
    rows = re.findall(r"^\| ([^|]+?) \| (\d+) \|", (DOCS / "price_list.md").read_text(encoding="utf-8"), re.M)
    in_document = {name: int(price) for name, price in rows}
    in_data = {s["name"]: s["price_eur"] for s in store.load_shop()["services"]}
    assert in_document == in_data


def test_faq_opening_hours_match_the_shop_data():
    shop, faq = store.load_shop(), (DOCS / "faq.md").read_text(encoding="utf-8")
    assert f"{shop['opens']} to {shop['closes']}" in faq
    assert f"{shop['lunch'][0]} to {shop['lunch'][1]}" in faq


def test_faq_names_every_holiday_the_shop_is_closed():
    faq = (DOCS / "faq.md").read_text(encoding="utf-8")
    for closed in store.load_shop()["closed_days"]:
        assert closed["name"] in faq, closed["name"]
