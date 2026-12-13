"""Keyword curation: deterministic tags and a rebuilt one-sentence summary.

The summary is rebuilt from the parts of the description: when the first
sentence reads "<frequency> <kind> of <subject>, <connector> <details>", it is
recomposed as "<article> <frequency> <kind> of <subject> covering <details>",
with the details deduplicated and capped; anything else keeps the cleaned-up
first sentence as before, unless it holds no letter or digit at all, in which
case the name stands in, and a name without one either falls back to the fixed
placeholder. All paths are capped at 160 characters.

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

# The frequency vocabulary is shared by the tag logic and the summary rebuild;
# both always look at name + description, in this order.
FREQUENCY_WORDS = ("hourly", "daily", "weekly", "monthly", "quarterly")
FREQUENCY_PATTERNS = [(re.compile(rf"\b{word}\b", re.IGNORECASE), word) for word in FREQUENCY_WORDS]

# The vocabulary the rebuilt summary is composed from.
KIND_WORDS = (
    "export",
    "snapshot",
    "list",
    "feed",
    "extract",
    "log",
    "register",
    "report",
    "table",
    "archive",
)
CONTAINS_VERBS = ("contains", "includes", "holds", "stores")
CONNECTORS = ("including", "with", "containing", "covering", "comprising", "featuring", "such as")
DETAIL_LIMIT = 5
SUMMARY_MAX_LENGTH = 160
SUMMARY_CUT_POSITION = 157
NO_SUMMARY = "No summary available."

KIND_PATTERN = re.compile(r"^(" + "|".join(KIND_WORDS) + r") of (.+)$", re.IGNORECASE)
CONTAINS_VERB_PATTERN = re.compile(r"^(" + "|".join(CONTAINS_VERBS) + r") (.+)$", re.IGNORECASE)
CONNECTOR_PATTERN = re.compile(r"\b(" + "|".join(CONNECTORS) + r")\b", re.IGNORECASE)
LEADING_FREQUENCY_PATTERN = re.compile(r"^(" + "|".join(FREQUENCY_WORDS) + r") ", re.IGNORECASE)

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
    """Derive deterministic tags and a rebuilt one-sentence summary for a dataset."""
    search_text = f"{name} {description}"
    tags = _topic_tags(search_text, name)
    if PII_PATTERN.search(search_text):
        _append_unique(tags, "PII")
    frequency = _frequency_word(name, description)
    if frequency is not None:
        _append_unique(tags, frequency)
    return tags, build_summary(name, description)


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


def _frequency_word(name: str, description: str) -> str | None:
    """The frequency word mentioned earliest in name + description."""
    search_text = f"{name} {description}"
    mentions = [
        (match.start(), word)
        for pattern, word in FREQUENCY_PATTERNS
        if (match := pattern.search(search_text)) is not None
    ]
    if not mentions:
        return None
    return min(mentions)[1]


def _append_unique(tags: list[str], tag: str) -> None:
    """Append a tag unless one with the same letters is already there."""
    if tag.lower() not in [existing.lower() for existing in tags]:
        tags.append(tag)


def build_summary(name: str, description: str) -> str:
    """Rebuild the summary from the parts of a matching description.

    A first sentence shaped "<frequency> <kind> of <subject>, <connector>
    <details>" becomes "<article> <frequency> <kind> of <subject> covering
    <details>". Anything else falls back to the cleaned-up first sentence.
    """
    text = _tidy_spaces(description)
    if not text:
        return _summarise(name, description)
    sentence = _strip_trailing_punctuation(_first_sentence(text))
    sentence = LEADING_FREQUENCY_PATTERN.sub("", sentence)
    kind, rest = _match_start(sentence)
    if kind is None:
        return _summarise(name, description)
    subject, details_text = _split_at_connector(rest)
    subject = subject.strip().rstrip(" ,")
    frequency = _frequency_word(name, description)
    if frequency is not None:
        subject = _tidy_spaces(re.sub(rf"\b{frequency}\b", "", subject, flags=re.IGNORECASE))
    if not subject:
        return _summarise(name, description)
    details = _detail_items(details_text)
    summary = _compose_summary(frequency, kind, subject, details)
    while len(summary) > SUMMARY_MAX_LENGTH and details:
        details = details[:-1]
        summary = _compose_summary(frequency, kind, subject, details)
    if len(summary) > SUMMARY_MAX_LENGTH:
        return _summarise(name, description)
    return summary


def _match_start(sentence: str) -> tuple[str | None, str]:
    """The kind and the remaining text when the sentence starts like the pattern."""
    match = KIND_PATTERN.match(sentence)
    if match is not None:
        return match.group(1).lower(), match.group(2)
    match = CONTAINS_VERB_PATTERN.match(sentence)
    if match is not None:
        return "dataset", match.group(2)
    return None, ""


def _split_at_connector(rest: str) -> tuple[str, str | None]:
    """The text before the first connector and after it; no connector means no details."""
    match = CONNECTOR_PATTERN.search(rest)
    if match is None:
        return rest, None
    return rest[: match.start()], rest[match.end() :]


def _detail_items(details_text: str | None) -> list[str]:
    """The cleaned-up detail items, deduplicated case-insensitively, capped at the limit."""
    if not details_text:
        return []
    items: list[str] = []
    seen: set[str] = set()
    for part in re.split(r",|\band\b", details_text, flags=re.IGNORECASE):
        item = _tidy_spaces(part)
        item = re.sub(r"^(?:and|or) ", "", item, flags=re.IGNORECASE)
        item = _strip_trailing_punctuation(item)
        if not item or item.lower() in seen:
            continue
        seen.add(item.lower())
        items.append(item)
        if len(items) == DETAIL_LIMIT:
            break
    return items


def _compose_summary(frequency: str | None, kind: str, subject: str, details: list[str]) -> str:
    """The composed summary sentence: article, frequency, kind, subject and details."""
    next_word = frequency if frequency is not None else kind
    article = "An" if next_word[0] in "aeiou" or next_word == "hourly" else "A"
    words = [article]
    if frequency is not None:
        words.append(frequency)
    words.extend((kind, "of", subject))
    summary = " ".join(words)
    if not details:
        return f"{summary}."
    return f"{summary} covering {_join_details(details)}."


def _join_details(items: list[str]) -> str:
    """Items joined with a comma between all but the last, which follows "and"."""
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + f" and {items[-1]}"


def _summarise(name: str, description: str) -> str:
    """The cleaned-up first sentence, or the name, or the fixed placeholder.

    A first sentence without a single letter or digit (``???``) says nothing,
    so the name stands in; a name without one either earns the placeholder.
    """
    sentence = _first_sentence(" ".join(description.split()))
    if not _has_letter_or_digit(sentence):
        sentence = " ".join(name.split())
    if not _has_letter_or_digit(sentence):
        return NO_SUMMARY
    summary = sentence[0].upper() + sentence[1:]
    summary = _strip_trailing_punctuation(summary) + "."
    if len(summary) > SUMMARY_MAX_LENGTH:
        summary = _strip_trailing_punctuation(_cut_at_word_boundary(summary)) + "..."
    return summary


def _has_letter_or_digit(text: str) -> bool:
    """Whether the text contains at least one letter or digit."""
    return any(character.isalnum() for character in text)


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


def _tidy_spaces(text: str) -> str:
    """The text with runs of whitespace collapsed and the ends trimmed."""
    return " ".join(text.split())
