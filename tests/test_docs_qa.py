"""Tests for document questions (garagedesk/docs_qa.py). Offline, no key. Run with:  uv run pytest"""
import json

import config
from garagedesk import docs_qa
from garagedesk.tools import DECLARATIONS, run_tool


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


def test_tokens_stem_and_use_synonyms():
    assert docs_qa.tokens("Bookings booked") == ["book", "book"]
    assert docs_qa.tokens("guarantee") == docs_qa.tokens("warranty")
    assert "the" not in docs_qa.tokens("the warranty")


def test_search_finds_the_right_section_first():
    cases = {
        "Can I pay with MB WAY?": "price_list#payment",
        "Are you open on Saturday?": "faq#opening-hours-and-location",
        "How long is the warranty on parts?": "warranty#what-is-covered",
        "Is it free to cancel?": "cancellation#cancelling-a-booking",
        "Do you repair Teslas?": "faq#cars",
    }
    for question, expected in cases.items():
        assert docs_qa.search(question)[0]["id"] == expected, question


def test_search_returns_nothing_for_an_unrelated_question():
    assert docs_qa.search("Do you sell pizza?") == []


def test_search_returns_at_most_top_k_best_first():
    results = docs_qa.search("cancel booking", k=2, min_score=0)
    assert len(results) == 2
    assert results[0]["score"] >= results[1]["score"]
    assert set(results[0]) == {"id", "document", "section", "text", "score"}


def test_the_agent_can_call_the_tool():
    assert "search_shop_docs" in {d["name"] for d in DECLARATIONS}
    result = run_tool("search_shop_docs", {"question": "warranty on parts"})
    assert result["sections"][0]["id"] == "warranty#what-is-covered"
    assert "how_to_answer" in result
    json.dumps(result)  # the tool result must be plain JSON for the API


def test_the_tool_says_so_when_nothing_answers():
    result = run_tool("search_shop_docs", {"question": "weather tomorrow"})
    assert result["sections"] == [] and "note" in result


def test_eval_set_meets_the_bar():
    """The eval set must keep working as the documents change: right section in the top 3 every time,
    first at least 90% of the time, and nothing returned for out-of-scope questions."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("eval_doc_search", config.ROOT / "scripts" / "eval_doc_search.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    summary, _ = module.evaluate()
    assert summary["hit@3"] == 1.0
    assert summary["hit@1"] >= 0.9
    done, total = map(int, summary["refusals"].split("/"))
    assert done == total
