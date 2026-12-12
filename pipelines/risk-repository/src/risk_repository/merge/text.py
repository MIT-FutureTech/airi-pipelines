import csv
import re
from collections.abc import Mapping, Sequence
from difflib import SequenceMatcher
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel

from risk_repository.merge.evidence import EvidenceItem

SHORT = 60
SIMILAR = 0.9
READABLE_ID_COLUMN = "Source_ReadableId"
CHECK_COLUMN = "Check"
TEXT_COLUMN = "Text"
ANSWER_COLUMN = "Answer"
ANSWERS = {"yes": True, "no": False}

_HEADING_CODE = re.compile(
    r"""
    ^(?:
        (?:
            \#\d+                                        # #4
          | [IVX]+(?:/[A-Z0-9]+)*\.                      # IV.  III/D/2.
          | [A-Za-z]*(?:-[A-Za-z]+)*-?\d+(?:\.\d+)*[.:]  # 4.  T11.  AITech-7.1:  CT-DR-2:
          | [A-Z][a-z]+\ \d+(?:\.\d+)*:                  # Domain 6:
        )\s+
      | \d+(?:\.\d+)+\s+(?=[A-Z])                        # 3.4 Security
    )
    (?=\S)
    """,
    re.VERBOSE,
)
_AFTER_HEADING = r"""
    (?:\s*\(Section[^)]*\))?
    (?:
        \s*:\s+
      | \.\s+(?=[A-Z])
      | [^\S\n]*\n\s*
      | \s+(?=(?:The|A|An|This|These)\b)
    )
    (?=\S)
"""
_BRACKETED = re.compile(r"\(([^()]+)\)")
_NAME_WORD = re.compile(r"\w+")
_WORD = re.compile(r"[a-z0-9]+")


class TextCheck(StrEnum):
    FULL_SENTENCE = "full sentence"
    QUOTE_ADDS = "quote adds to description"


class AnswerKey(BaseModel, frozen=True):
    """What an answer is matched on: the text's words, so that edits to case, spacing
    or punctuation keep the answer."""

    source_readable_id: str
    check: TextCheck
    words: tuple[str, ...]


class TextQuestion(BaseModel, frozen=True):
    """A judgement about one risk's text that the clean-up leaves to a person."""

    source_readable_id: str
    check: TextCheck
    text: str

    @property
    def key(self) -> AnswerKey:
        return AnswerKey(
            source_readable_id=self.source_readable_id,
            check=self.check,
            words=tuple(_words(self.text)),
        )


class CleanedText(BaseModel, frozen=True):
    """`quote` is set when the supporting quote should be the first evidence item."""

    name: str
    description: str
    quote: EvidenceItem | None
    questions: tuple[TextQuestion, ...]


def strip_heading_code(text: str) -> str:
    """Drop the section number or code a paper puts before a heading, as in `4.1 Bias`,
    and the brackets around a heading that follows one, as in `#12 (Defamation)`."""
    stripped, count = _HEADING_CODE.subn("", text.strip(), count=1)
    bracketed = _BRACKETED.fullmatch(stripped)
    return bracketed.group(1) if count and bracketed else stripped


def strip_name_heading(text: str, name: str) -> str:
    """Drop a heading that repeats the risk's name from the start of a passage, as in
    `Misuse (Section 5): For this risk area …` or `Privacy Invasion The privacy …`.

    A name followed by only a space is taken as a heading if the next word starts a
    sentence the usual way, since it may instead begin a longer title.
    """
    words = _NAME_WORD.findall(name)
    if not words:
        return text
    name_pattern = r"\W+".join(map(re.escape, words))
    heading = re.compile(f"(?i:{name_pattern}){_AFTER_HEADING}", re.VERBOSE)
    match = heading.match(text)
    return text[match.end() :] if match else text


def repeats_name(text: str, name: str) -> bool:
    """Whether `text` says nothing but some or all of `name`, ignoring case and
    punctuation."""
    return _contains(_words(name), _words(text))


def says_more(quote: str, description: str) -> bool:
    """Whether a quote adds to a description.

    It does not if one holds the other, if they differ only in wording, or if the quote
    is short enough to be a heading.
    """
    quote_words, description_words = _words(quote), _words(description)
    if (
        len(quote) < SHORT
        or _contains(quote_words, description_words)
        or _contains(description_words, quote_words)
    ):
        return False
    return SequenceMatcher(None, description_words, quote_words).ratio() < SIMILAR


def clean_text(
    *,
    source_readable_id: str,
    name: str,
    description: str,
    supporting_quote: str,
    page: int | None,
    evidence: Sequence[EvidenceItem],
    answers: Mapping[AnswerKey, bool],
) -> CleanedText:
    """Tidy a new risk's name and description.

    Heading codes go, and so does a heading that repeats the name at the start of the
    description or quote. The description is the first of the risk's description and its
    supporting quote that says more than the name, or nothing. It starts with a capital
    letter and, if short, is one line that ends with a period only when it is a full
    sentence. A quote that says more than the description becomes evidence, unless it
    already is.

    Without an answer, a short description is taken not to be a sentence and a quote to
    add to the description.
    """
    name = _one_line(strip_heading_code(name))
    own = strip_name_heading(strip_heading_code(description), name)
    quote = strip_name_heading(strip_heading_code(supporting_quote), name)
    questions: list[TextQuestion] = []

    cleaned = next((text for text in (own, quote) if not repeats_name(text, name)), "")
    if cleaned:
        cleaned = cleaned[0].upper() + cleaned[1:]
    if cleaned and len(_one_line(cleaned)) < SHORT:
        cleaned = _one_line(cleaned)
        sentence = TextQuestion(
            source_readable_id=source_readable_id,
            check=TextCheck.FULL_SENTENCE,
            text=cleaned,
        )
        questions.append(sentence)
        cleaned = cleaned.rstrip(".,;:")
        if answers.get(sentence.key, False):
            cleaned += "."

    first_evidence = None
    if (
        not repeats_name(own, name)
        and says_more(quote, own)
        and not any(_contains(_words(item.quote), _words(quote)) for item in evidence)
    ):
        adds = TextQuestion(
            source_readable_id=source_readable_id,
            check=TextCheck.QUOTE_ADDS,
            text=quote,
        )
        questions.append(adds)
        if answers.get(adds.key, True):
            first_evidence = EvidenceItem(text="", page=page, quote=quote)

    return CleanedText(
        name=name,
        description=cleaned,
        quote=first_evidence,
        questions=tuple(questions),
    )


def read_answers(path: Path) -> dict[AnswerKey, bool]:
    """Read the answered questions in a CSV file, skipping those left blank."""
    answers: dict[AnswerKey, bool] = {}
    with path.open(newline="") as file:
        for row in csv.DictReader(file):
            answer = row[ANSWER_COLUMN].strip().lower()
            if not answer:
                continue
            if answer not in ANSWERS:
                raise ValueError(
                    f"{row[READABLE_ID_COLUMN]}: {row[ANSWER_COLUMN]!r} is not "
                    + " or ".join(ANSWERS)
                )
            question = TextQuestion(
                source_readable_id=row[READABLE_ID_COLUMN],
                check=TextCheck(row[CHECK_COLUMN]),
                text=row[TEXT_COLUMN],
            )
            answers[question.key] = ANSWERS[answer]
    return answers


def _contains(whole: list[str], part: list[str]) -> bool:
    width = len(part)
    return any(
        whole[start : start + width] == part for start in range(len(whole) - width + 1)
    )


def _one_line(text: str) -> str:
    return " ".join(text.split())


def _words(text: str) -> list[str]:
    return _WORD.findall(text.lower().replace("&", " and "))
