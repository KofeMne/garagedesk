"""Questions over the shop's documents: find the right sections and hand them to Gemini.

The documents in shop_docs/ are short Markdown files with one `##` section per
topic (docs/DATA.md). This module splits them into those sections, so search can
return one section instead of a whole file.
"""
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

WORD = re.compile(r"[a-z0-9]+")


def stem(word):
    """A very small stemmer: 'booking', 'booked' and 'bookings' all become 'book'."""
    for ending in ("ings", "ing", "ed", "es", "s"):
        if len(word) > len(ending) + 2 and word.endswith(ending):
            return word[: -len(ending)]
    return word


def tokens(text):
    words = WORD.findall(text.lower().replace("mb way", "mbway").replace("no-show", "noshow"))
    return [stem(w) for w in words if w not in STOPWORDS]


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
