"""Tests for document questions (garagedesk/docs_qa.py). Offline, no key. Run with:  uv run pytest"""
import config
from garagedesk import docs_qa


def test_every_document_splits_into_its_sections():
    sections = docs_qa.load_sections()
    headings = {}
    for path in config.DOCS_DIR.glob("*.md"):
        headings[path.stem] = [l[3:].strip() for l in path.read_text(encoding="utf-8").splitlines()
                               if l.startswith("## ")]
    assert len(sections) == sum(len(h) for h in headings.values())
    for s in sections:
        assert s.heading in headings[s.id.split("#")[0]]
        assert s.text and not s.text.startswith("#")  # the body, without its heading


def test_section_ids_are_unique():
    ids = [s.id for s in docs_qa.load_sections()]
    assert len(ids) == len(set(ids))


def test_tokens_stem_and_drop_common_words():
    assert docs_qa.tokens("Bookings booked") == ["book", "book"]
    assert "the" not in docs_qa.tokens("the warranty")
