"""Keyword curation: deterministic tags and a one-sentence summary.

The curator is a pure, total function of the name and the description: no
network, no randomness, no stored state, and it never raises for any string
input. It is async only so a real model can replace it later; this
implementation never waits.
"""

import re
from collections.abc import Awaitable, Callable
from string import punctuation, whitespace

Curator = Callable[[str, str], Awaitable[tuple[list[str], str]]]

MAX_TOPIC_TAGS = 3
MIN_TOPIC_TAGS = 2
MIN_FALLBACK_WORD_LENGTH = 3
MAX_SUMMARY_LENGTH = 160
SUMMARY_CUT_POSITION = 157

TOPIC_RULES: list[tuple[re.Pattern[str], list[str]]] = [
    (re.compile(r"\b(trades?|traded|trading)\b", re.IGNORECASE), ["trading", "finance"]),
    (re.compile(r"\b(settles?|settled|settlements?)\b", re.IGNORECASE), ["settlements"]),
    (re.compile(r"\b(counterparty|counterparties)\b", re.IGNORECASE), ["counterparties"]),
    (re.compile(r"\b(positions?)\b", re.IGNORECASE), ["positions"]),
    (re.compile(r"\b(portfolios?|holdings?)\b", re.IGNORECASE), ["portfolio"]),
    (
        re.compile(
            r"\b(instruments?|security|securities|equity|equities|bonds?)\b",
            re.IGNORECASE,
        ),
        ["securities"],
    ),
    (re.compile(r"\b(risks?)\b", re.IGNORECASE), ["risk"]),
    (re.compile(r"\b(payments?|remittances?)\b", re.IGNORECASE), ["payments", "finance"]),
    (re.compile(r"\b(transactions?)\b", re.IGNORECASE), ["finance", "transactions"]),
    (re.compile(r"\b(invoices?|billing)\b", re.IGNORECASE), ["billing", "finance"]),
    (re.compile(r"\b(ledgers?|accounting|journals?)\b", re.IGNORECASE), ["accounting", "finance"]),
    (re.compile(r"\b(prices?|pricing|quotes?)\b", re.IGNORECASE), ["pricing", "markets"]),
    (re.compile(r"\b(markets?)\b", re.IGNORECASE), ["markets"]),
    (re.compile(r"\b(compliance|regulat\w*|kyc|aml)\b", re.IGNORECASE), ["compliance"]),
    (re.compile(r"\b(audits?|auditing)\b", re.IGNORECASE), ["audit", "compliance"]),
    (re.compile(r"\b(employees?|staff|headcount|payroll)\b", re.IGNORECASE), ["HR", "employees"]),
    (re.compile(r"\b(inventory|stock|skus?)\b", re.IGNORECASE), ["inventory"]),
    (re.compile(r"\b(warehouses?)\b", re.IGNORECASE), ["warehouse", "operations"]),
    (
        re.compile(r"\b(shipments?|logistics|delivery|deliveries)\b", re.IGNORECASE),
        ["logistics", "operations"],
    ),
    (re.compile(r"\b(suppliers?|vendors?|procurement)\b", re.IGNORECASE), ["procurement"]),
    (re.compile(r"\b(sales|revenue|orders?)\b", re.IGNORECASE), ["sales"]),
    (re.compile(r"\b(marketing|campaigns?)\b", re.IGNORECASE), ["marketing"]),
    (re.compile(r"\b(logs?|telemetry|metrics|events?)\b", re.IGNORECASE), ["telemetry"]),
    (re.compile(r"\b(tickets?|support)\b", re.IGNORECASE), ["support"]),
    (re.compile(r"\b(surveys?|feedback)\b", re.IGNORECASE), ["feedback"]),
]

PII_WORDS = (
    "customer",
    "customers",
    "employee",
    "employees",
    "staff",
    "email",
    "emails",
    "phone",
    "address",
    "addresses",
    "date of birth",
    "dob",
    "salary",
    "salaries",
    "passport",
    "personal",
)
PII_PATTERN = re.compile(r"\b(" + "|".join(PII_WORDS) + r")\b", re.IGNORECASE)

FREQUENCY_TAGS = ("hourly", "daily", "weekly", "monthly", "quarterly")
FREQUENCY_PATTERNS = [(re.compile(rf"\b{tag}\b", re.IGNORECASE), tag) for tag in FREQUENCY_TAGS]

STOP_WORDS = {
    "the",
    "and",
    "for",
    "with",
    "data",
    "dataset",
    "datasets",
    "file",
    "files",
    "table",
    "tables",
    "list",
    "records",
    "export",
    "feed",
}

SENTENCE_ENDS = ".!?"
ABBREVIATIONS = ("e.g.", "i.e.", "etc.", "vs.")


async def curate(name: str, description: str) -> tuple[list[str], str]:
    """Derive deterministic tags and a one-sentence summary for a dataset."""
    search_text = f"{name} {description}"
    tags = _topic_tags(search_text, name)
    if PII_PATTERN.search(search_text):
        _append_unique(tags, "PII")
    frequency = _frequency_tag(search_text)
    if frequency is not None:
        _append_unique(tags, frequency)
    return tags, _summarise(name, description)


def _topic_tags(search_text: str, name: str) -> list[str]:
    """Tags from the topic rules, topped up with name words when there are too few."""
    tags: list[str] = []
    for pattern, rule_tags in TOPIC_RULES:
        if pattern.search(search_text):
            for tag in rule_tags:
                _append_unique(tags, tag)
    if len(tags) >= MIN_TOPIC_TAGS:
        return tags[:MAX_TOPIC_TAGS]
    for word in name.split():
        candidate = word.lower()
        if (
            len(candidate) >= MIN_FALLBACK_WORD_LENGTH
            and candidate.isalnum()
            and candidate not in STOP_WORDS
            and candidate not in [tag.lower() for tag in tags]
        ):
            tags.append(candidate)
            if len(tags) == MIN_TOPIC_TAGS:
                break
    return tags


def _frequency_tag(search_text: str) -> str | None:
    """The first frequency word that appears in the text, in the order listed."""
    for pattern, tag in FREQUENCY_PATTERNS:
        if pattern.search(search_text):
            return tag
    return None


def _append_unique(tags: list[str], tag: str) -> None:
    """Append a tag unless one with the same letters is already there."""
    if tag.lower() not in [existing.lower() for existing in tags]:
        tags.append(tag)


def _summarise(name: str, description: str) -> str:
    """The cleaned-up first sentence of the description, or the name if it is empty."""
    sentence = _first_sentence(" ".join(description.split()))
    if not sentence:
        sentence = " ".join(name.split())
    summary = (sentence[0].upper() + sentence[1:]) if sentence else ""
    summary = _strip_trailing_punctuation(summary) + "."
    if len(summary) > MAX_SUMMARY_LENGTH:
        summary = _strip_trailing_punctuation(_cut_at_word_boundary(summary)) + "..."
    return summary


def _first_sentence(text: str) -> str:
    """The text up to the first real sentence end, or the whole text."""
    for index, char in enumerate(text):
        if char in SENTENCE_ENDS and _ends_sentence(text, index):
            return text[: index + 1]
    return text


def _ends_sentence(text: str, index: int) -> bool:
    """Whether the `.`, `!` or `?` at this position really ends the sentence.

    A sentence end must be followed by whitespace or the end of the text, so a
    period inside a number or version such as ``v2.1`` or ``3.5`` never counts;
    a period right after an abbreviation such as ``e.g.`` does not count either.
    """
    if index + 1 < len(text) and not text[index + 1].isspace():
        return False
    if text[: index + 1].lower().endswith(ABBREVIATIONS):
        return False
    return True


def _cut_at_word_boundary(text: str) -> str:
    """The text cut at the last space before the summary cut position."""
    head = text[:SUMMARY_CUT_POSITION]
    cut = head.rfind(" ")
    if cut != -1:
        head = head[:cut]
    return head


def _strip_trailing_punctuation(text: str) -> str:
    """The text without trailing punctuation or whitespace."""
    return text.rstrip(punctuation + whitespace)
