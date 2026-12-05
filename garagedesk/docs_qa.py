"""Questions over the shop's documents: find the right sections and hand them to Gemini.

The documents in shop_docs/ are short Markdown files with one `##` section per
topic (docs/DATA.md). We split them into those sections and rank them with BM25,
a classic keyword-search score: a section scores high when it contains the
question's words, and rare words count more than common ones. The agent then
gets the best two or three sections as a tool result, not the whole folder, and
answers from them only.

Why keyword search and not embeddings: the documents are small and written by
us, the questions use the same words as the documents ("warranty", "cancel",
"pay"), and BM25 runs offline, so the tests need no key. A small list of
synonyms covers the common ways a customer says the same thing ("guarantee",
"refund"). scripts/eval_doc_search.py measures how often the right section
comes first.
"""
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache

import config

STOPWORDS = set("""
a an the and or but if of to in on at for with by from as is are was were be been being do does did
i you we they he she it my your our their me us them this that these those what which who whom how
when where why can could would should will shall may might must have has had not no yes any some
there here than then so too very just also into about up out over after before again only own same
please tell know want need get let
""".split())

# A customer's word -> the word the documents use. Keep it short: each line is a real way of asking.
SYNONYMS = {
    "guarantee": "warranty", "guaranteed": "warranty", "guarantees": "warranty",
    "cost": "price", "costs": "price", "much": "price", "expensive": "price", "cheap": "price", "fee": "price",
    "refund": "deposit", "money": "deposit",
    "reschedule": "change", "move": "change", "postpone": "change",
    "late": "late", "delay": "late",
    "open": "open", "opening": "open", "close": "open", "closed": "open", "hours": "open",
    "weekend": "weekends", "saturday": "weekends", "sunday": "weekends",
    "address": "where", "located": "where", "location": "where", "find": "where",
    "parking": "parking", "park": "parking",
    "pay": "payment", "paying": "payment", "card": "payment", "cash": "payment", "mbway": "payment",
    "invoice": "invoice", "receipt": "invoice", "nif": "invoice",
    "broken": "fault", "faulty": "fault", "defect": "fault",
    "claim": "claim", "complain": "claim", "complaint": "claim",
    "electric": "electric", "ev": "electric", "tesla": "electric", "motorbike": "motorcycles",
    "show": "missed", "noshow": "missed",
}

WORD = re.compile(r"[a-z0-9]+")


def stem(word):
    """A very small stemmer: 'booking', 'booked' and 'bookings' all become 'book'."""
    for ending in ("ings", "ing", "ed", "es", "s"):
        if len(word) > len(ending) + 2 and word.endswith(ending):
            return word[: -len(ending)]
    return word


def tokens(text):
    words = WORD.findall(text.lower().replace("mb way", "mbway").replace("no-show", "noshow"))
    out = []
    for w in words:
        if w in STOPWORDS:
            continue
        # look the word up as written and as stemmed, so "teslas" finds "tesla"
        w = SYNONYMS.get(w) or SYNONYMS.get(stem(w)) or w
        out.append(stem(w))
    return out


@dataclass
class Section:
    id: str            # "faq#opening-hours-and-location": file name and heading
    document: str      # the file's `#` title
    heading: str       # the `##` heading
    text: str          # the section's Markdown, without its heading
    terms: Counter = field(default_factory=Counter, repr=False)

    def as_result(self, score):
        return {"id": self.id, "document": self.document, "section": self.heading,
                "text": self.text, "score": round(score, 2)}


def slug(text):
    return "-".join(WORD.findall(text.lower()))


def split_document(path):
    """One Section per `##` heading. The `#` title and the line under it are not a section."""
    title, sections, heading, lines = path.stem, [], None, []

    def close():
        if heading:
            body = "\n".join(lines).strip()
            # the heading counts twice: a word in the heading says more about the section than one in the text
            terms = Counter(tokens(f"{heading} {heading} {body}"))
            sections.append(Section(f"{path.stem}#{slug(heading)}", title, heading, body, terms))

    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            title = line[2:].split(":", 1)[-1].strip()
        elif line.startswith("## "):
            close()
            heading, lines = line[3:].strip(), []
        elif heading:
            lines.append(line)
    close()
    return sections


@lru_cache(maxsize=1)
def load_sections(folder=None):
    folder = folder or config.DOCS_DIR
    return tuple(s for path in sorted(folder.glob("*.md")) for s in split_document(path))


def bm25(query_terms, sections, k1=1.5, b=0.75):
    """Score every section for the query. Standard BM25 (Robertson and Zaragoza, 2009)."""
    n = len(sections)
    avg_len = sum(sum(s.terms.values()) for s in sections) / n
    scores = []
    for s in sections:
        length, score = sum(s.terms.values()), 0.0
        for term in set(query_terms):
            tf = s.terms.get(term, 0)
            if tf == 0:
                continue
            df = sum(1 for other in sections if term in other.terms)
            idf = math.log(1 + (n - df + 0.5) / (df + 0.5))
            score += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * length / avg_len))
        scores.append(score)
    return scores


def search(query, k=None, min_score=None):
    """The k best sections for `query`, best first. Sections under min_score are left out,
    so a question the documents do not answer gets an empty list instead of a wrong guess."""
    k = k or config.DOCS_TOP_K
    min_score = config.DOCS_MIN_SCORE if min_score is None else min_score
    sections = load_sections()
    scores = bm25(tokens(query), sections)
    ranked = sorted(zip(scores, sections), key=lambda pair: pair[0], reverse=True)
    return [s.as_result(score) for score, s in ranked[:k] if score >= min_score]
